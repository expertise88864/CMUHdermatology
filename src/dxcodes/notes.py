"""從病歷文字（病史、徵候、處置）找出診斷，換成診斷碼。只讀文字，不碰醫院系統。

規則（使用者定案 2026-12-23）：
  * 高血壓、ESRD 這類過去病史：不管哪一天寫的都列出。這一次的診斷、處置有寫到，或和這一次的診斷合成一個代碼的才先勾；
    整份病歷只有這些時照舊先勾（使用者 2026-12-27：健保署門診編碼指引，沒有影響這次醫療的過去病史不編成次診斷）。
  * 皮膚科診斷：只看最近日期那一段。確定的診斷全部先勾；r/o、疑似的全部列出、不先勾（使用者 2026-12-27，同一份指引：不宜編疑似診斷）；較早日期的也列出來。
  * 優先帶三個月內的。寫了日期而且超過三個月的皮膚科診斷另外放、不建議，視窗裡先收起來（使用者 2026-12-25）；沒寫日期的當成三個月內。
    「8. r/o …」這樣接續編號的新項目沒寫日期時，不算在上一項的舊日期裡：列出來、不先勾（使用者 2026-12-25）。
  * 病史開頭沒有日期的皮膚科診斷，當成一直都有的病，也帶入。
  * 分三種（`Reading`）：確定有的照上面的規則；不確定的列出來附原文、不建議；病歷寫沒有的（否認、no、(-)、已排除、家族史）另外放。
  * 不確定：縮寫有好幾種意思、「no DM, HTN 後面又接別的話」看不出 HTN 有沒有、只有一個公開來源的病名、前面的字可能讓它變成別的病。
  * 縮寫照勾選的科別認（`specialty.py`）。
  * 病人已經有同一類（代碼前三碼相同）的就不再加。
症狀、檢查、外傷史不算診斷；太容易和一般英文字混淆的縮寫（AS、ALL、PE…）不認。
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from bisect import bisect_right
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from functools import lru_cache
from itertools import accumulate
from typing import NamedTuple

from . import catalog, context, general, injuries, narrow, phrases, places, shorthand, sites, specialty, words
from . import names as reviewed
from .book import Book, visit
from .dates import ITEM_DAY, dates, entries, three_months_before
from .phrases import CLAUSE, DENIED, DOUBTFUL, FAMILY, PAST, SKIP, TOLD

HISTORY, SIGNS, PLAN = "病史", "徵候", "處置"
_MOST_DOUBTFUL = 10
_MOST_OLD = 8
TOO_OLD = "超過三個月"


def _trigger(clause: str, text: str) -> bool:
    """「after URI」「嘴唇皰疹後一週」：說的是什麼之後開始的，不是這次的診斷。"""
    at = clause.find(text)
    return at >= 0 and bool(_AFTER_IT.search(clause[:at]) or _THEN.match(clause, at + len(text)))


class Finding(NamedTuple):
    code: str
    name: str               # 正式中文名稱
    text: str               # 病歷裡寫的字
    skin: bool
    unsure: bool = False    # r/o、疑似
    spare: bool = False     # 同一排其他的 r/o、較早日期的皮膚科診斷：列出來，但不建議
    problem: int = 0        # 第幾個問題；同一個問題的鑑別診斷號碼相同，其他病史是 0
    when: str = ""          # 哪一次寫的
    doubt: str = ""         # DOUBTFUL、DENIED、FAMILY；空的是確定有
    quote: str = ""         # 不確定、寫沒有的：病歷原文
    past: bool = False      # 已經好了、別人說的：這一次有確定的診斷時就收起來，不必問


class Reading(NamedTuple):
    found: list[Finding]        # 最該帶入的在前面
    doubtful: list[Finding]
    denied: list[Finding]       # 包含家人的（`doubt` 是 FAMILY）


class _Entry(NamedTuple):
    """字典裡的一個詞：直接是代碼，或「@」加上部位診斷的字母。"""
    code: str
    skin: bool


_B_OR_C = {code: kinds for kinds in (("B18.1", "B19.10"), ("B18.2", "B19.20")) for code in kinds}
#: 「慢性」說的要是這個肝炎，不是同一句裡的別的病（「慢性濕疹, B肝」）
_LASTING = re.compile(r"chronic|carrier|\bCH[BC]\b|慢性|帶原", re.I)
_LASTS_BEFORE = re.compile(r"(?:chronic|慢性?)\s*(?:(?:active|persistent|inactive|viral|病毒性)\s*)*(?:(?:hepatitis\s*)?[BC]\s*型?\s*(?:肝炎?|virus)?\s*(?:、|,|/|\+|and|&|及|和|與)\s*)?(?:hepatitis\s*|病毒性)?$", re.I)
_LASTS_AFTER = re.compile(r"\s*(?:肝炎|virus|infection|感染|型)?\s*(?:(?:/|、|,|&|\+|and|及|和)\s*(?:H[BC]V|[BC]型?肝炎?|hepatitis [BC])\s*)?[,，(（:：]?\s*(?:(?:inactive|healthy|asymptomatic|不活動性?)\s*)?(?:chronic|carrier|慢性|帶原)", re.I)
_INJURY = _Entry("S", True)     # 外傷：代碼由 `injuries` 決定


# ── 哪些字不認 ──
_NEVER = frozenset("抽菸 抽煙 吸菸 吸煙 all ie pe ed dr gu du pu pd tn at an au pa cp ev rd sch net mac mono frequency urgency falls stent "
                   "smoking smoker tobacco pso nsd lap sob te ps gpt got cal sad cup pop bite burn mm nl "
                   "cancer tumor rash fever infection infestation overweight".split())
#: 徵候裡常拿來描述外觀的字：前面有「A:」「Imp」或 r/o 才當成診斷
_LOOKS = frozenset("blister scar ulcer abrasion bruise contusion laceration puncture callus freckles pruritus erythema keratosis "
                   "abscess milia milium striae edema nevus mole corn boil stye crabs petechiae petechia purpura papilloma ganglion hypopyon pseudofolliculitis 傷口 瘀青 刺傷 擦傷 割傷 頭皮屑 白斑 lichenification dandruff cicatrix photosensitivity itching 搔癢 "
                   "hyperkeratosis parakeratosis acanthosis spongiosis acantholysis papillomatosis dyskeratosis 角化過度 comedone blackhead whitehead proteinuria hematuria ascites splenomegaly epistaxis vertigo 蛋白尿 血尿 腹水 脾腫大 流鼻血 眩暈".split())
#: 和一般的字或用藥寫法撞在一起的縮寫：要全部大寫，而且前面有「A:」「Imp」或 r/o
_CAPITALS = frozenset("bad hs ga ppd ten en pg lm tv iga igh lsa pws ffa edp dpn as mr ms mg ar cap age als".split())
#: 小寫時是一般的字（heating pad、gist of、caps）
_UPPER = frozenset("dress carp pad pac gist caps calm calms crest mis mash hap cap dic tao pan".split())
_NOT_DIAGNOSES = re.compile(r"O8[0-4]|R(?!23\.[13])|T(?!69\.1|78\.[23])|[SVWXY~]|Z(?!94)|D3[7-9]|D4[0148]|L98\.9")      # L98.9：「skin lesions」只是在描述
#: 官方索引裡只有一個字的條目很多是「abnormal」「skin」這種一般的字；像病名的，或列在這裡的才認
_DISEASE = re.compile(r"(?:itis|osis|oma|emia|iasis|pathy|rrhea|ism|derma|dermia|plasia|trophy|cele|ectasia|ectasis|penia|plegia|philia|dactyly|"
                      r"cephaly|cephalus|toxicosis|rrhagia|malacia|onychia|trichia|trichosis|hidrosis|cheilia|glossia|mastia|thelia)$")
_ONE_WORD = frozenset((
    "zoster pellagra achalasia acne albinismus alopecia angina aniridia anthrax arrhythmia asthma beriberi birthmark blepharochalasis botulism bph bubo bulimia "
    "bunion buphthalmos calciphylaxis calculus callosity callus canker carcinoid cataract chalazion chancre chancroid cheilopalatoschisis "
    "chickenpox chilblain chloasma chondrodystrophia chorea cicatrix cirrhosis clavus clubfoot coldsore comedo coproporphyria cowpox "
    "craniorachischisis craniotabes cryptococcus cryptorchid dandruff dementia dengue dermatochalasis dermatophytid dermatophytide diabetes "
    "diphtheria diverticulum dysautonomia dysentery eclampsia ecthyma ectropion eczema eczematid emphysema empyema enanthema endophthalmos "
    "enophthalmos entropion ephelides ephelis epicanthus epilepsy epispadias epulis erysipelas erysipeloid erythema erythrasma erythroplakia "
    "exomphalos exophthalmos favus flu gangrene gastroparalysis gastroschisis glaucoma goiter gonorrhea gout gumma hemangioma hemophilia "
    "hemopneumothorax hemorrhoid hemothorax hernia herpangina herpes hirsuties hives hookworm hordeolum hydrocele hydrocephalus hydronephrosis "
    "hydropneumothorax hydrosalpinx hydrothorax hydroureter hypersomnia hypertension hyphema hypochondriac hypophosphatasia hypopyon hypospadias "
    "hypotension ileus impetigo influenza insomnia intertrigo intussusception keloid keratoconus kerion kwashiorkor lentigo lepra leprosy "
    "leukemia lichen lichenification lissencephalia lymphoma macrotia malaria measles megacolon melasma microtia migraine miliaria milium "
    "miscarriage molluscum monilethrix monkeypox morphea mpox mumps narcolepsy nephronophthisis neuroleprosy neurosyphilis nystagmus obesity "
    "onychauxis onycholysis onychomadesis onychoschizia orf osteophyte ozena palatoschisis paraphimosis paratyphoid parulis pemphigoid pemphigus "
    "pertussis phimosis photodermatitis photosensitivity piedra piles pinguecula pinta pinworm plague pneumomediastinum pneumonia pneumothorax "
    "polydactyly pompholyx porphyria preeclampsia protoporphyria prurigo pruritus pseudopelade pseudotumor psoriasis pterygium purpura pyometra "
    "quinsy rabies rachischisis ranula rhinophyma rickets rickettsialpox ringworm rosacea roseola rubella rupia scabies scar scarlatina "
    "schizophrenia sciatica sclerema scleroderma scrofula scrofuloderma scurvy seborrhea sepsis shingles spondylolisthesis spondylolysis sprue "
    "stillbirth strabismus stroke sunburn symblepharon syphilid syphilis syringobulbia syringomyelia tetanus thrombocytopenia tinea torticollis "
    "toxoplasmosis trachoma trichotillomania tuberculid typhoid typhus urticaria varicella varicocele varicose varix verruca vitiligo wart "
    "xanthelasma xerophthalmia zona ainhum amblyopia anisometropia ankyloblepharon anodontia aphakia azoospermia bacterid blepharospasm bronchospasm candidid cardiomegaly "
    "cardiospasm cataplexy cheiropompholyx cheloid choledocholith cholera chondrolysis chylothorax coccydynia croup cystinuria dacryolith darier dermatographia "
    "dermographia dextrocardia dysthymia dystonia epidermophytid equinovarus erythermalgia erythromelalgia esotropia exotropia fibromyalgia gastroparesis "
    "hemianopia hemopericardium hemoperitoneum homocystinuria hydrometra hyperopia hypopnea lagophthalmo lymphedema malocclusion myopia myxedema nephrotic "
    "onychorrhexis papilledema paraparesis pelade phenylketonuria podagra polyhydramnio oligohydramnio polymyalgia presbycusis presbyopia progeria pyosalpinx "
    "pyothorax quadriparesis sarcoid scleromyxedema smallpox squint thrombasthenia tinnitus tophi trichorrhexis tuberculide vaginismus volvulus vulvodynia xerostomia").split())
#: 皮膚科自己的診斷，只看最近日期；其餘都當成過去病史。紅斑性狼瘡、類風濕這類全身性的病也算過去病史
_SKIN = re.compile(specialty.SKIN_CODES)
#: 感冒、腸胃炎這類短期的病，也只看最近日期
_SHORT = re.compile(r"A0|A4[019]|B34|J0|J1|J2[01]|T78|K52|N10|N30|N34|N39\.0|N61|N7[0-7]|H00|H10|H60|H66|U07")
#: 病歷只寫病名時，不要選到這些更嚴重或復發的代碼
_WORSE = re.compile(r"\bin (?:relapse|remission)|with coma|crisis or storm$|with .*crisis|orchitis|complications$")
#: 病歷裡寫這個字時的意思，和診斷碼快查的第一個結果不同
_IN_NOTES = {"dm": "E11.9", "皮膚癌": "C44.90", "skin cancer": "C44.90", "paronychia": "L03.019", "甲溝炎": "L03.019", "甲周炎": "L03.019", "urticaria": "L50.9", "蕁麻疹": "L50.9", "tinea": "B35.9", "wart": "B07.9", "verruca": "B07.9", "疣": "B07.9",
             "uremic pruritus": "L29.8", "herpes simplex": "B00.9", "chickenpox": "B01.9", "varicella": "B01.9", "水痘": "B01.9", "std": "A64", "性病": "A64", "phn": "B02.29", "postherpetic neuralgia": "B02.29",
             "hyperhidrosis": "L74.519", "多汗症": "L74.519", "hair loss": "L65.9", "掉髮": "L65.9", "dka": "E11.10", "vaginitis": "N76.0", "urethritis": "N34.2",
             "陰道炎": "N76.0", "尿道炎": "N34.2", "proteinuria": "R80.9", "hematuria": "R31.9", "ascites": "R18.8", "splenomegaly": "R16.1", "epistaxis": "R04.0", "vertigo": "R42", "蛋白尿": "R80.9", "血尿": "R31.9", "腹水": "R18.8", "脾腫大": "R16.1", "流鼻血": "R04.0", "眩暈": "R42",
             "secondary syphilis": "A51.39", "graves disease": "E05.00", "lung abscess": "J85.2", "肺膿瘍": "J85.2", "mumps": "B26.9", "腮腺炎": "B26.9"}
_SPECIFIC = re.compile(r"(?:\b(?:ckd|chronic kidney disease)|慢性腎臟?病(?:變)?)\W{0,3}(?:stage|st\.?|g|第)?\W{0,2}(?:([1-5]|iv|v|i{1,3})\s?([ab])?(?![a-z0-9])|([一二三四五])(?=期))", re.I)
_HEPATITIS = re.compile(r"(?<![a-z])([BC])\s*(?:型)?肝炎?", re.I)
_CKD = {"1": "N18.1", "i": "N18.1", "2": "N18.2", "ii": "N18.2", "3": "N18.30", "iii": "N18.30", "3a": "N18.31", "3b": "N18.32", "iiia": "N18.31", "iiib": "N18.32", "4": "N18.4",
        "iv": "N18.4", "5": "N18.5", "v": "N18.5"}

# ── 病名前後的字 ──
#: 這些字緊接在病名前面時是另一個病；合起來查不到代碼就不列，寧可漏掉也不要給錯的
_CHANGES = re.compile(r"(?:\b(?:gestational|neonatal|newborn|congenital|hereditary|familial|patholog(?:ic|ical)|juvenile|infantile|postpartum|puerperal|traumatic|tuberculous|malignant|"
                      r"secondary|autoimmune|pseudo|non|(?:drug|steroid|radiation|alcohol|chemo(?:therapy)?|exercise)[- ]?(?:induced|related|associated)?)|"
                      r"(?:妊娠|先天|新生兒|遺傳|家族|病理|繼發|續發|外傷|幼年|嬰兒|惡性|藥物|類固醇)(?:性|型|引起的?|誘發的?)?|接觸(?:到|過)?|\b(?:exposure to|exposed to|contact with))[\s\-]*$", re.I)
#: 「scabies with secondary eczema」「; secondary skin infection」說的是現在一起有的
_ALSO_INFECTED = frozenset(("L01", "L02", "L03", "L08", "L30"))
_WITH_SECONDARY = re.compile(r"(?:\b(?:with|c|w/|and)|[+&,，]|^)\s*secondary\s+$", re.I)
_PREGNANT = re.compile(r"\s*-?\s*(?:(?:with|in|during|of|related to)\s+)?pregnan|\s*(?:合併|併)?(?:懷孕|妊娠)", re.I)
#: 一般的英文字，不是拼錯的病名（chance fracture 不是 chancre）
_ORDINARY = frozenset("month sclaes sclae sclaly scaley chance change changes scale scales scabs crust papers plague event wants warms prior acute lichens".split())
#: 這些字不會讓一般的病名變成別的病
_PLAIN = frozenset("acute chronic mild moderate severe recurrent persistent primary diffuse generalized localized disease disorder syndrome with without right left bilateral unspecified "
                   "type specified other infection infective infectious simple common adult senile history".split())
_WORD = re.compile(r"[a-z0-9]+")
_LATIN_WORD = re.compile(r"^[a-z]+(?:is|us|um|ta|osa|ica|ba|sea|lex|oma|ema|lor|ans|ens)$|^(?:zoster|plantar)$")      # 病名後半的拉丁字（pedis、cruris、areata）；一般英文字不拿來猜
_PEOPLE = re.compile(r"([A-Z][a-z]+(?:-[A-Z][a-z]+)+)(?:'s)? (?:syndrome|disease)")
_ABBREVIATION = re.compile(r"(?<![A-Za-z0-9])(?!\d)[A-Z0-9][A-Za-z0-9]*(?:-[A-Z0-9]+)?(?![A-Za-z0-9])")
#: 病名旁邊的一般用字；其他出現在官方病名裡的字緊貼著時，可能是更長的另一個病
_ORDINARY_NEAR = _PLAIN | frozenset(
    "with for over has had have under after due without chronic old was were not suspect flare before recurrent post generalized right out known than lesion suspected versus resolved previous from stage grade "
    "secondary more contact stable exclude can deny probable clinically query patient left all multiple superficial cause caused cryotherapy carrier include itching itchy paint risk new may exposure day intact "
    "subacute use complicated complicating involvement involving classified elsewhere early late small large body skin cutaneous form condition pain painful bleeding wound following associated related by "
    "treatment therapy during symptom change abnormal normal episode total subtotal extensive widespread active inactive inflamed infected inflammatory complete partial moderate low high short middle single unilateral long "
    "onset childhood male female adult elderly age year month week operation surgery laser incision excision steroid topical oral injection phototherapy biopsy trauma scratch stress food drug induced aggravated type status "
    "minimal slight faint trace marked obvious noticeable one two three four five six ten bil rt lt only class residual remaining left total here there today now new old few several many another other same since x also still just very quite treated improving worse worsening progressive persistent refractory intractable unspecified history past underlying possible likely typical atypical classic main major minor site area region upper lower both side "
    "sacral sacrum coccyx heel ischial ischium trochanter trochanteric trunk extremity limb external internal and the but also still now again since until near around between scalp face facial nose ear neck hand foot body fold crease flexural patch plaque papule nodule vesicle pustule "
    "work benign pathology patho path biopsy report pre biologic evaluation invasive confirmed scaly dry wet oozing crusted erythematous red brown black white pigmented hyperpigmented eczematous family clinical diagnosis diagnosed syndrome disorder disease mite test positive negative group level case".split())
#: 只寫在病名後面、不會變成別的病的字：病情、時間、用藥、檢查
_ORDINARY_AFTER = _ORDINARY_NEAR | frozenset(
    "superimposed hurley diet lifestyle relapse relapsed relapsing back partially slightly fully response respond responding resistant controlled uncontrolled well poorly off continue continued increase increased decrease decreased reduce reduced plan follow followed "
    "return returned recent recently often slowly rapidly spread spreading extend extending persist persisting remain remained similar minimal daily weekly monthly nightly pls please see seen note noted discharge discharged consult consulted "
    "consultation opd ward school job summer winter spring autumn weather heat cold sun sweat sweating sleep sleeping itch burning tender tenderness swelling swell warm peel peeling erosion ulcerated ulceration pus drainage removal clear cleared "
    "suture extraction shave shaved shaving paring removed heal healed healing methotrexate acitretin isotretinoin minocycline doxycycline tacrolimus cyclosporine colchicine prednisolone puva light iga ige salt pasi easi scorad dlqi bsa vigro formation self elbows knees legs shin shins wrists ankles arms forearms thighs calves faces hands fingers toes palms soles cheeks ears eyelids buttocks axillae groins lips nails ears heels backs feet trunk extremities extremity limbs baby infant boy girl worker farmer cook teacher student housewife patient elder".split())
#: 皮膚病前面的部位、樣子
_ORDINARY_BEFORE_SKIN = frozenset(
    "less controlled uncontrolled uncomplicated relapsing remitting resistant current currently longstanding classical asymptomatic symptomatic symmetric symmetrical asymmetric patchy big thick seasonal summer occupational pediatric his her plus "
    "impression provisional working plantar palmar palmoplantar dorsal volar extensor distal proximal lateral medial anterior posterior frontal occipital parietal temporal abdominal truncal interdigital periungual perioral periocular postauricular retroauricular "
    "papular vesicular papulovesicular back nape chin cheek temple forehead eyelid lip chest breast trunk abdomen flank axilla groin buttock thigh calf shin leg arm elbow knee wrist ankle toe toenail fingernail finger palm sole web inframammary intergluteal gluteal perianal genital vulvar scrotal penile nasal labial periorbital infraorbital submental cervical thoracic lumbar inguinal axillary".split())
_TURNS_INTO = re.compile(r"[痣瘤癌疹瘡斑疣炎性狀]|病變|肉芽")
_ORDINARY_ADJECTIVE = re.compile(r"(?:慢|急|亞急|復發|反覆|頑固|嚴重|廣泛|瀰漫|泛發|全身|全面|局部|輕|中度|中|重|持續|間歇|對稱|單側|雙側|季節|特發|原發|自發|多發|老年|成人|明顯|典型|活動|感染|搔癢|發炎|續發|次發|色素|糜爛|"
                                r"角化|增生|多處|單一|新發|進行|暫時|習慣|頑強|難治|非典型|炎症|典)[性型樣狀]$")
#: 「AML, in remission」「lung cancer, RLL」：逗號後面說的還是同一個病
_QUALIFIER = re.compile(r",(?=\s*(?:foot,? and mouth|and mouth disease|(?:a|de)scending aorta|pyoderma gangrenosum|and acne syndrome|in (?:CR|remission)|recurrent|congenital|nontraumatic|functional|juvenile|stage|poor(?:ly)? control\w*|(?:RU|RM|RL|LU|LL)L|L5.S1|unspecified)\b)", re.I)
#: 「背部痣」「左手臂的痣」「臉部多顆痣」：前面只寫了部位、幾顆
_SOME = r"(?:(?:多發性?|良性|[一二兩三多數\d]+[顆個處])的?)?"
_PLACE_BEFORE = r"(?:[左右雙兩側手腳足臂腿背胸腹臉頰額眉鼻唇耳頸頭皮肩臀膝踝肘腕指趾掌底部上下大小前後腰]{1,6}的?)?"
_ALONE = re.compile(r"\s*(?:(?:A|imp(?:ression)?|dx|diagnosis|診斷|評估)\s*[:：]\s*)?(?:\d{1,2}[.)]\s*)?" + _SOME + _PLACE_BEFORE + _SOME
                    + r"([痣疣癬癤癰疤繭])\s*(?:[(（]?(?:s/p|術後)|[(（]" + _PLACE_BEFORE + r"[)）]|[,，]|$)", re.I)      # 平常「痣」一個字太容易誤認
_ONE_CHARACTER = {"痣": "@h", "疣": "B07.9", "癬": "B35.9", "癤": "@m", "癰": "@n", "疤": "L90.5", "繭": "L84"}
_COLOURS = frozenset("紅黑褐棕白紫黃灰藍粉")
_CHRONICUS = re.compile(r"\bLSC\b|simplex|神經性|\beczema$|濕疹$", re.I)              # 寫的是診斷，不是在描述樣子
_SOME_CANCER = re.compile(r"C44\.\d0")                               # 沒說是哪一種皮膚癌的代碼
_ANY_SKIN_CANCER = re.compile(r"\bskin\b|皮膚癌|皮膚(?:之)?惡性", re.I)       # 只說是皮膚癌，沒說是哪一種
_WEBBED = re.compile(r"webbed|syndactyl|[併蹼]", re.I)
_ECZEMAS = re.compile(r"L2[0-68]")                                   # L27 是藥疹，和濕疹沒有關係
_STUCK_RO = re.compile(r"\b(r/o)(?=[a-z]{4})", re.I)                  # 「r/opsoriasis」
_STUCK_ITEM = re.compile(r"(?<=[a-z])(?=\d{1,2}\.[A-Za-z]{4})")       # 「1.psoriasis2.tinea」
_THEN_GONE = re.compile(r"[;；。]\s*(?=(?:(?:now|already|all|has|have|is|was|been|都|現已|目前|後來)\s*)*(?:resolved|healed|cured|cleared|subsided|痊癒|已痊癒|已好|好了)\s*(?:$|[.;；。\n]))", re.I)      # 「ER for urticaria; now resolved」
_DOTTED = re.compile(r"(?<![A-Za-z.])(?:[A-Z]\.){2,4}(?=[\s,;)]|$)")       # 「V.V. over soles」
_MYOSITIS = re.compile(r"gottron|heliotrope|shawl sign|V[- ]sign|mechanic'?s? hands?|anti-?(?:MDA|TIF|Mi-?2|Jo)|amyopathic|myositis", re.I)
#: 以前得過、現在沒有的：用「個人病史」的代碼
_PAST = {code: past for past, codes in (item.split("=") for item in (
    "Z85.3=C50 Z85.820=C43 Z85.828=C44 Z85.038=C18 Z85.048=C20 Z85.118=C34 Z85.46=C61 Z85.028=C16 Z85.05=C22 Z85.41=C53 Z85.42=C54 Z85.43=C56 Z85.51=C67 Z85.528=C64 Z85.850=C73 Z85.71=C81 "
    "Z85.72=C82,C83,C84,C85 Z85.6=C91,C92,C93,C94,C95 Z85.818=C10,C11,C13 Z85.810=C02 Z85.01=C15 Z85.07=C25 Z85.841=C71 Z85.21=C32 Z85.47=C62 Z86.73=I60,I61,I63 I25.2=I21 Z86.11=A15 "
    "Z86.711=I26 Z86.718=I82 Z87.11=K25,K26,K27 Z87.01=J1 Z86.010=K63.5 "
    "Z87.442=N20 Z87.440=N39.0 Z86.73=G45 Z86.32=O24.4 Z86.74=I46 Z86.61=G0 Z86.14=A49 Z87.310=M80,M48.5 Z87.410=N87 Z86.16=U07 Z86.19=B17,B18,B19,A51,A52,A53 Z98.49=H25,H26").split()) for code in codes.split(",")}
#: 兩個一起寫時官方有合併碼的：（有這個, 和這個, 改成, 前一個要不要拿掉）
_BOTH = (("I25.10", "I20.9", "I25.119", True), ("I25.10", "I20.0", "I25.110", True), ("K74.60", "I85.00", "I85.10", False), ("K74.60", "I85.01", "I85.11", False),
         ("K70.30", "I85.00", "I85.10", False), ("K70.30", "I85.01", "I85.11", False), ("U07.1", "J18.9", "J12.82", False), ("G30.9", "F03.90", "F02.80", False), ("E11.9", "M14.60", "E11.610", True))
_ADJECTIVE = re.compile(r"\band (?:\w+(?:ic|al|ous|ive|ar)|contact|atopic|acute)$")
_ONLY_GRADE = re.compile(r"(?:\W|grade|stage|type|class|level|phase|degree|\d+[a-c]?|[ivx]+)+", re.I)
_LOOKS_LIKE = re.compile(r"\b(?:interface|perivascular|spongiotic|psoriasiform|lichenoid|vacuolar|granulomatous|perifollicular|lymphocytic)\s+(?:and\s+\w+\s+)?$", re.I)      # 病理上的樣子
_ONLY_CAUSES = frozenset(("塵蟎", "mite", "mites", "染髮劑", "長頭", "小肉芽", "sclerotic plaque", "sclerotic plaques", "cayenne pepper spots", "cayenne pepper spot", "keratotic lesion", "keratotic lesions", "破皮", "neutrophilia"))        # 是原因、是在描述外觀，不是診斷
#: 單獨寫多半是在說檢查：列出來問，不先勾
_TESTS = frozenset(("g6pd", "ebv", "cmv", "肉瘤"))
_FINE = re.compile(r"\s*[:：]?\s*(?:\(?\s*[-−–]|ok\b|normal|level|neg|check|正常|WNL)", re.I)
#: 平常只當成描述的字，寫在病史一行開頭、後面接部位時：真的是在寫診斷
_LEADS = frozenset("abscess milia milium corn corns callus calluses nevus nevi mole moles".split())
_TREATED = re.compile(r"\s*[:：]?\s*(?:s/p\b|for excision|excis|remov|shav|laser|cryo|LN2|extract|par(?:ed|ing))", re.I)
_VULVA = re.compile(r"\b(?:vulva\w*|labi(?:a|um|al)|clitor\w*)\b|外陰|陰唇", re.I)
_DOSE = re.compile(r"\d\s*(?:#|tab|cap|mg|ml|g\b|cc)", re.I)
_ANOTHER = re.compile(r"(?:\b(?:another|additional)\b|另外?有?|還有)[^,，;；。:：]{0,8}$", re.I)
_DRAINED = re.compile(r"\bI\s*&\s*D\b|incision (?:and|&) drain|切開|引流|排膿", re.I)
_LIGHT = re.compile(r"照光|照射|UVB|308|excimer|準分子", re.I)
_COMMA = re.compile(r"[,，]\s*")
_CONFIRMED = re.compile(r"\s*(?:is\s+|was\s+)?(?:confirmed|proved|proven|證實|確診)", re.I)
#: 最近一次寫了這些新的病，就算不是皮膚科代碼，更早的皮膚科診斷也不先勾
_REPLACES = re.compile(r"M3[0-6]|D86|D89|E80|C8[1-6]|A[0-8]|B")
_WITH_DIABETES = {"L92.1": "620", "G62.9": "42", "I73.9": "51", "K31.84": "43", "H26.9": "36", "I96": "52"}
_SIGNS = re.compile(r"I78\.1|L65\.9|L81\.[0689]|L92\.9|L90\.5|M25\.[45]|M54|M62\.81|M79\.(?!7)|D49\.2|L94\.[34]|K12\.[01]|K13\.[17]|K14|L85\.[13]|H02\.72|H10\.9|H20\.05|L60\.[18]|L75\.0|I95\.9|L98\.8|L91\.8|G51\.0|"
                    r"N48\.5|N76\.6|D69\.2|L53|L21\.0|L44\.9|E88\.1|L29|L73\.1|L68\.9|K05|H11\.23|N50\.89|D72\.10|L60\.2|L81\.3|L97|L98\.49|I83\.90|R(?!73)")
#: 處置欄已經寫了診斷時，只寫在徵候欄的這些多半是那個病的樣子
_ON_EXAM = re.compile(rf"(?:{_SIGNS.pattern})|L73\.8|L90|L30\.9|L28\.0|L02|L60|L70\.0|L73\.9|L08\.9|L84|D36\.1|D23\.9|N64\.0|L95\.0|H1[0-6]|L98\.4|L13\.9")
#: 好了就是好了的病：寫「已經好了」而且這一次有別的診斷時，不必再問
_ACUTE = re.compile(r"B0|B3[5-7]|B8[5-8]|L0|L2[2-57]|L30|L42|L5[01]|L70|L84|K3[5-7]|J")
_WHICH_YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)|\d+\s*(?:years?|yrs?|y)\s*ago|年前", re.I)
#: 現在病史裡的誘因、伴隨的不舒服：有真正的診斷時也只列出來
_COMPLAINTS = re.compile(r"J0[0-6]|M25\.5|H57\.1|H92\.0|H04\.12|N92\.6|M79\.(?!7)|M54")
_BESIDE = frozenset(("I78.1", "L92.9", "L98.8"))                      # 和病名寫在同一句的「telangiectasia」「granulation tissue」
_ONLY_SAID = frozenset(("癢疹", "痣", "黑痣", "mole", "moles", "pimple", "pimples", "青春痘", "痘痘", "睡不著", "失眠"))
_AFTER_IT = re.compile(r"\b(?:after|post|following|since)[\s-]+(?:an?\s+|recent\s+)?(?:[\w-]+\s+(?:use\s+)?for\s+(?:an?\s+)?)?$", re.I)
_THEN = re.compile(r"\s*(?:之?後|\d+\s*(?:天|週|周|個月)後)")
_WHOLE_BODY = re.compile(r"M3[0-6]|D86|E80|Q8|D89")                  # 會有皮膚表現的全身性疾病
_PLAN = re.compile(r"\s*(?:\d{1,2}[.)]\s*)?(?:P|plan|tx|treatment|處置|治療計[畫劃])\s*[:：]", re.I)
_CARED = re.compile(r"I1[0-6]|E(?:0[89]|1[013])\.")                 # 高血壓、糖尿病的代碼
#: 「HTN control」「DM med」「monitor BP for HTN」：在照顧這個病，但單靠這一句不當成診斷
_CARE = re.compile(r"(?<!pulmonary )(?<!portal )(?<!ocular )(?<!intracranial )\b(HTN|hypertension|(?:type\s*(?:[12]|I{1,2})\s+)?(?:(?:T[12])?DM|diabetes))\s+(?:diet\s+|sugar\s+|BP\s+)?(?:control|meds?\b(?:\s+refill)?|medicat\w*(?:\s+refill)?|medicine|drugs?\b|pills?\b|f/u)"
                   r"|(?:\b(?:monitor|check|recheck|measure|follow|control)\s+)?\b(?:BP|blood pressure|sugar|HbA1c)\s+(?:for|due to|d/t)\s+(HTN|hypertension|(?:type\s*(?:[12]|I{1,2})\s+)?(?:(?:T[12])?DM|diabetes))\b", re.I)
_OBJECTIVE = re.compile(r"\s*(?:O|PE|P/E|exam(?:ination)?|理學檢查)\s*[:：]", re.I)
_SECTION = re.compile(r"\s*(?:\d{1,2}[.)]\s*)?(?:[SOA]|imp(?:ression)?|dx|diagnosis|assessment|診斷|評估)\s*[:：]", re.I)
_PAST_LIST = re.compile(r"\s*(?:PH|PMHx?|past (?:medical )?(?:history|hx)|underlying(?: disease)?s?|過去病史|病史)\s*[:：]", re.I)
#: 處置欄裡單獨寫的「TV」「abscess, right forearm」就是診斷，不必寫「A:」
_BEFORE_ALONE = re.compile(r"\s*(?:\d{1,2}[.)]\s*)?(?:(?:excise|excision(?: of)?|remove|shave|cryo(?: for)?)\s+(?:\d{1,2}\s+)?)?(?:(?:multiple|bilateral|left|right|chronic|acute|recurrent|generali[sz]ed|severe|mild|persistent|diffuse|locali[sz]ed|a|an)\s+)*(?:(?:corn|callus|nevus|scar|wart)s?\s+and\s+)?", re.I)
_AFTER_ALONE = re.compile(r"\s*(?:$|superimposed\b|[,，(（/、+&?？]|[x×*]\s*\d|(?:about\s+)?\d+(?:\.\d+)?\s*(?:[x*×/]\s*\d+(?:\.\d+)?\s*)?[cm]m\b|(?:rather|not)\b|r/?o\b|only\b|f/?u\b|dx\b|since\b|for \d|(?:over|on|of|at|in)\s|(?:R|L|rt|lt|left|right|bil|bilateral)\b)", re.I)
_TINEAS = {"pedis": "B35.3", "cruris": "B35.6", "corporis": "B35.4", "capitis": "B35.0", "barbae": "B35.0", "unguium": "B35.1", "manuum": "B35.2", "manus": "B35.2", "manum": "B35.2", "faciei": "B35.8"}
_AND_TINEA = re.compile(rf"\s*(?:,|/|&|\+|\band\b|\bet\b|\bwith\b)+\s*(?:and\s+)?({'|'.join(_TINEAS)})\b", re.I)          # 「tinea corporis et cruris」
_DIALYSIS = re.compile(r"[^,，;；。]{0,20}?(?:洗腎|透析|\b(?:HD|H/D|CAPD|dialysis|hemodialysis)\b)", re.I)
_NEXT_PLACE = re.compile(r"\s*(?:[,，、:：&+]|\band\b|[和與及])?\s*((?:(?!and\b)[A-Za-z]+\.?[ ]*){1,4}|[一-鿿]{1,7}?)(?=\s*(?:$|[,，;；。、&+()（）/]|and\b|[和與及]))", re.I)      # 「nevi: left palm, left sole」一處一處地讀
_WITH_IT = re.compile(r"\s*(?:[,，、+/&]|\band\b|[和及與])+\s*(?:multiple\s+)?", re.I)       # 「wart + corn」
_NEXT_WORD = re.compile(r"\s*[:：]?\s+([A-Za-z]{3,})")
#: 「breast cancer s/p RT」「RT 25 fx」是放射治療，不是右邊；「s/p RT knee surgery」是右邊
_RADIATION = re.compile(r"(?:(?<=s/p )|(?<=post )|(?<=after )|(?<=under )|(?<=during )|(?<=received )|(?<=[a-z] and )|(?<=\+ ))RT(?=\s*(?:$|[,，;；.)）\n+]|(?:for|on|in|since|x|\d)\b))|\bRT(?=\s*(?:\d+\s*(?:fx|fr|c?Gy)|planned|done|completed|finished|course|field)\b)", re.I | re.M)
_BOTH_SIDES = re.compile(r"\b(?:(?:right|rt|r)\s*(?:and|&|\+)\s*(?:left|lt|l)|(?:left|lt|l)\s*(?:and|&|\+)\s*(?:right|rt|r))(?=\s+[a-z])", re.I)       # 「right and left leg ulcer」
_AND_PLACE = re.compile(r"[,，、;；+&]|\band\b|[和與及]|(?=\b(?:R|L|Rt|Lt|right|left)\b)|(?=[左右])", re.I)
_MANY_PLACES = re.compile(r"\b(?:limbs|extremities|generali[sz]ed|widespread|whole body|diffuse|disseminated)\b|全身|四肢|多處|到處", re.I)
_ITCHING = re.compile(r"\bpruritus\b|搔癢症", re.I)
_ONLY_LOOK = re.compile(r"I78\.1|L90\.5|L81|B34\.9")                             # 寫在診斷欄也只是另一個病的樣子
_LUPUS = re.compile(r"M3[2-6]|L93")
_ATTACK = re.compile(r"\battack\b|發作", re.I)                        # 「gout attack」只算那一次的
#: 名稱裡沒說是哪一處的
_NO_SITE = re.compile(r"unspecified (?:parts?|sites?|upper|lower|limb|ear|eye|hand|foot|side)|skin, unspecified|^(?:Cutaneous abscess|Cellulitis|Furuncle|Carbuncle), unspecified|unspecified site")
_VOLUME = re.compile(r"\d+\s*ml", re.I)                               # 「ILI 0.2 ml」不是 mucolipidosis II
#: 排版用的一長串空白、線、點：縮短，不然後面的規則會越找越慢
#: 「scald burn R hand 2nd degree」「燙傷 二度」→ 先寫度數
_BURN_AT = re.compile(r"\b((?:(?:chemical|acid|alkali(?:ne)?|caustic) )?)(?:scald |thermal )?burns?\s+(?:of |on )?((?!\d|(?:first|second|third)\b)[^,;，；&()\n]{1,25}?)\s*,?\s*((?:1st|2nd|3rd|first|second|third)[- ]degree)\b", re.I)
_BURN_THEN_DEGREE = re.compile(r"((?:化學性?|強?[酸鹼]性?)?(?:燒燙?|燙|灼)傷)\s*([一二三][度級])")
_SCALD = re.compile(r"(?<=degree )(?:scald|thermal)\s+(?=burn)", re.I)
#: 病理報告一罐一罐寫：「(A) back: BCC (B) R arm: SK」
_EACH_JAR = re.compile(r"(?=[(（][B-H][)）]\s*[A-Za-z一-鿿])[(（][B-H][)）]\s*(?=[^()（）\n]{1,30}[:：])")
_SPACES = re.compile(r"[^\S\n]{3,}")
_LONG_RUN = re.compile(r"([^\w])\1{3,}")
#: 「clinically SK」：當天病理報告是別的病時，臨床的印象不算
_THOUGHT = re.compile(r"(?:\bclin(?:ical(?:ly)?|\.)?(?:\s*\b(?:dx|diagnosis|impression|suspect\w*|favou?r\w*|looks? like|as|r/o)\b)*\s*[:：=]?\s*(?:an?\s+)?|臨床(?:上)?(?:診斷|懷疑|像|為|是|看)*\s*[:：]?\s*)$", re.I)
_STROKE = re.compile("I6[0-3]")
_PALSY = re.compile(r"\s*(?:with|w/|\+|,|and|合併|併)?\s*(?:\w+\s+)?(?:sided\s+)?(?:hemiplegia|hemiparesis|偏癱)", re.I)
# 糖尿病是第幾型：寫在病名裡、前面或後面都算，中間只可以隔著這幾個字。後面接著別的東西的型別（type 1 hypersensitivity）不是糖尿病的
_OTHER_TYPES = (r"(?!\W{0,3}(?:hypersens|(?:allergic |drug )?reaction|allerg|collagen|inflamm|immun|interferon|IFN|cytokine|helper|T[- ]?(?:cell|helper)|Th\d|respiratory|resp\b|RF\b|lepra"
                r"|neurofib|NF\b|RTA\b|renal tubular|MI\b|myocard|cryoglob|HRS\b|hepatorenal|autoimmune|error|skin|HSV|herpes|rosacea|psoria|HAE\b|angioedema|CRPS|SMA\b|過敏|反應|膠原|呼吸|發炎|單純|疱疹|皰疹|酒糟|乾癬|血管|痲瘋))")
_BESIDE_DM = r"mellitus|insulin|dependent|diet|sugar|control|med\w*|refill|f/u|follow[- ]?up"
_WHICH_TYPE = {n: (re.compile(rf"\bT{n}(?=DM)|{mark}", re.I), re.compile(rf"(?:[\s()（）,，-]|{_BESIDE_DM})*{mark}{_OTHER_TYPES}", re.I),
                   re.compile(rf"(?:{mark}|(?:^|[:：]|\d[.)])[\s(（]*{mark}[\s)）]*[,，])(?:[\s()（）-]|{_BESIDE_DM})*$", re.I))
               for n, mark in (("1", r"(?:type\s*(?:1|I)\b|第\s*[一1]\s*型)"), ("2", r"(?:type\s*(?:2|II)\b|第\s*[二2]\s*型)"))}
_NOT_YET = re.compile(r"未|沒|不|準備|考慮|\b(?:no|not|without|before|pre|plan|consider|refuse[ds]?)\b", re.I)
_KIND_AFTER = re.compile(r"\s*[,，]\s*(cutaneous|amyopathic|acute|chronic|subacute|irritated|inflamed|infected|bullous|recurrent|disseminated)\b(?!\s+[a-z])", re.I)
_NOTHING: Mapping[str, str] = {}
_LONGEST = 8                        # 一個診斷最多幾個英文字；中文最多幾個字是這個的兩倍


@lru_cache(maxsize=None)
def _entry(code: str) -> _Entry:
    """同一個代碼共用一份，少占記憶體。"""
    return _Entry(code, bool(_SKIN.match(code)))


def _dotted(code: str) -> str:
    """HIS 裡的代碼有時沒有小數點：N186 → N18.6。"""
    return f"{code[:3]}.{code[3:]}" if len(code) > 3 and code[3] != "." else code


def _one_off(one: str, other: str) -> bool:
    """只差一個字母：多一個、少一個、打錯一個，或相鄰兩個打反。"""
    same = next((n for n, (a, b) in enumerate(zip(one, other, strict=False)) if a != b), min(len(one), len(other)))
    a, b = one[same:], other[same:]
    return a[1:] == b[1:] or a[1:] == b or a == b[1:] or a[:2] == b[:2][::-1] and a[2:] == b[2:]


def _is_short(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9/\-]{2,7}", name)) and sum(c.isupper() for c in name) > 1


def _quote(clause: str, start: int, end: int) -> str:
    """這個字前後的病歷原文，太長就截短。"""
    before, after = " ".join(clause[:start].split()), " ".join(clause[end:].split())
    before, after = (before if len(before) < 25 else "…" + before[-24:].partition(" ")[2]), (after if len(after) < 25 else after[:24].rpartition(" ")[0].rstrip(",;:") + "…")
    gap = " " if clause[start - 1:start].isspace() else "", " " if clause[end:end + 1].isspace() else ""
    return f"{before}{gap[0]}{' '.join(clause[start:end].split())}{gap[1]}{after}".strip()


def _chinese_names(name: str) -> list[str]:
    """「疥癬(疥瘡)」兩個都是病名；「肛門搔癢症」也有人寫「肛門搔癢」。"""
    whole, inside = re.sub(r"\s*[(（][^)）]*[)）]", "", name), re.findall(r"[(（]([^()（）]+)[)）]", name)
    names = [name, whole, *(part for part in inside if len(part) > 1 and re.search(r"[瘡斑癬症病炎疹瘤癌疣瘍疾]$", part))]
    return [*names, *(one[:-1] for one in names if len(one) > 4 and one.endswith("症"))]


_KINDS = r"nummular|discoid|dyshidrotic|asteatotic|plaque|guttate|pustular|inverse|erythrodermic|allergic|irritant|atopic|seborr?h?o?eic|stasis"
#: 「psoriasis, plaque type」「contact dermatitis, allergic, nickel」：哪一種寫在後面
_KIND_BEHIND = re.compile(rf"\b((?:contact |hand )?(?:eczema|dermatitis)|psoriasis)\s*(?:[,，:：]\s*|[(（]\s*)({_KINDS})(?:[- ]type)?\s*[)）]?(?=\s*(?:$|[,，;；。&+/\n]|and\b))", re.I | re.M)
_LEG_SITE = r"(?:(?:both|bil(?:ateral)?|L|R|Lt|Rt|left|right)\.?\s+)?(?:medial |lateral )?(?:ankles?|malleol(?:us|i|ar)|shins?|calf|calves|lower legs?|pretibial(?: area)?)"
_OTHER_ULCER = r"(?<!pressure )(?<!venous )(?<!stasis )(?<!arterial )(?<!ischemic )(?<!diabetic )(?<!DM )(?<!neuropathic )(?<!chronic )(?<!varicose )(?<!vasculitic )(?<!decubitus )(?<!no )"
_LEG_ULCER = re.compile(rf"{_OTHER_ULCER}\bulcers?\s*(?:[,，]\s*|(?:over|on|at|of)\s+|\s)(?:the\s+)?({_LEG_SITE})\b", re.I)
_ULCER_OF_LEG = re.compile(rf"{_OTHER_ULCER}\b({_LEG_SITE})\s+ulcers?\b", re.I)
#: 「venous leg ulcer, left ankle」「pressure L ankle ulcer」：已經說了是哪一種潰瘍，不改寫成慢性潰瘍
_WHICH_ULCER = re.compile(r"\b(?:pressure|venous|stasis|arterial|isch?a?emic|diabetic|DM|neuropathic|varicose|vasculitic|decubitus|traumatic|malignant|aphthous|genital|oral)\b[^,，;；。:：\n]*$", re.I)


def _chronic_ulcer(m: re.Match[str]) -> str:
    return m[0] if _WHICH_ULCER.search(m.string[max(m.start() - 60, 0):m.start()]) else f"chronic ulcer, {m[1]}"


_FINE_SIDE = re.compile(r"[左右][手腳腿臂足踝膝腳]{1,2}\s*(?:正常|沒事|無異常|ok\b)", re.I)
#: 讀之前先把寫法整理成規則認得的樣子，依序做
_TIDY = ((re.compile(r"\bdeg\.?(?=\s+(?:burn|scald))", re.I), "degree"), (re.compile(r"\bnon[- ]melanoma", re.I), "nonmelanoma"), (_KIND_BEHIND, r"\2 \1"), (_LEG_ULCER, _chronic_ulcer), (_ULCER_OF_LEG, _chronic_ulcer),
         (_FINE_SIDE, " "), (re.compile("內踝|外踝"), "腳踝"), (re.compile("(?<![腳足])踝"), "腳踝"), (re.compile("黃褐斑塊"), "黃褐色斑塊"), (_RADIATION, "radiotherapy"), (_BOTH_SIDES, "bilateral"), (_EACH_JAR, "; "), (_BURN_AT, r"\3 \1burn \2"), (_SCALD, ""), (_BURN_THEN_DEGREE, r"\2\1"),
         (_THEN_GONE, " "), (_STUCK_RO, r"\1 "), (_STUCK_ITEM, " "))


def _tidied(text: str) -> str:
    for pattern, new in _TIDY:
        text = pattern.sub(new, text)
    return injuries.joined(_DOTTED.sub(lambda m: m[0].replace(".", ""), text))


def _diabetes_type(clause: str, start: int, end: int) -> str:
    """`clause[start:end]` 是糖尿病那個詞：病歷寫是第 "1" 還是 "2" 型，沒寫是空字串。"""
    for said in (lambda inside, _after, _before: inside.search(clause[start:end]), lambda _inside, _after, before: before.search(clause[:start]),
                 lambda _inside, after, _before: after.match(clause, end)):         # 病名裡寫的最準，再來是緊接在前面的
        if kind := next((n for n, rules in _WHICH_TYPE.items() if said(*rules)), ""):
            return kind
    return ""


def _which_diabetes(one: Finding, clause: str) -> str:
    """寫了是哪一型的糖尿病，就只算那一型（代碼前三碼）；只寫 DM 時是空字串。"""
    said = one.code[:3] != "E11" or any(_diabetes_type(clause, at.start(), at.end()) for at in re.finditer(re.escape(one.text), clause, re.I))
    return one.code[:3] if said else ""


class Reader:
    """把整本診斷碼整理成「病歷上會寫的詞 → 代碼」。做好之後就不再需要 `Book`，只占一點記憶體。"""

    def __init__(self, book: Book) -> None:
        self._symptoms: set[str] = {*_LOOKS, "ear wax", "earwax", "maculopapular eruption"}
        self._unspecified: set[str] = set()
        self._no_site: set[str] = set()
        self._slashed: set[str] = set()                                     # 本來就有斜線的名稱（SJS/TEN）
        self._names: dict[str, str] = {}                                    # 用得到的代碼 → 正式中文名稱
        self._words: dict[str, _Entry] = {}
        self._bags: dict[str, _Entry] = {}                                  # 官方英文索引，和字的順序無關
        self._common = {code: n for n, code in enumerate((*general.COMMON, *(c for c in catalog.COMMON if c[0] != "@")))}
        self._members = {key: places.members_of((book.codes[n], book.sites[n], book.english[n]) for n in rows if visit(book.codes[n]) in ("", "A"))
                         for key, rows in book.members.items()}
        #: 要選部位的每一組：沒寫部位時的代碼，和整組的代碼
        self._unsited = [(vague, {member.code for member in members}, key) for key, members in self._members.items() if (vague := places.chosen(key, members, ""))]
        for name, codes in reviewed.many().items():                            # 有兩種以上可能的說法；逐條審過的病名最優先
            self._add(f"{codes} ", (name,))                                 # 有空格＝看不準，只列出來
            for code in codes.split():
                self._remember(book, code)
        for code, said in reviewed.rows():
            self._remember(book, code)
            self._add("@" + group if (group := book.groups[book.row[code]]) else code, said)
        for key, members in self._members.items():
            for member in members:
                self._remember(book, member.code)
            self._add("@" + key, [catalog.GROUP[key].name, catalog.GROUP[key].english, *catalog.GROUP[key].aliases.split("、")])
        self._hurts = injuries.every_code()
        for code in (*self._hurts, *_B_OR_C):
            self._remember(book, code)
        self._learn(book, general.MEANS, symptoms=True)
        self._learn(book, catalog.ALIASES)
        self._learn(book, general.ALIASES)
        alone = {words.bag(word) for word in _ONE_WORD}
        for bag, code in book.by_term.items():
            single = " " not in bag
            if not _NOT_DIAGNOSES.match(code) and (bag in alone or _DISEASE.search(bag) if single else len(bag.split()) <= _LONGEST):
                self._remember(book, code)
                self._bags.setdefault(bag, _entry(code))
        self._known = set(self._bags)
        self._official(book)
        self._learn_more(book)
        for code in ("I11.0", "I12.0", "I12.9", "I13.0", "I13.2", "E09.22", "E10.22", "E11.22", "E13.22", *(f"{kind}.{how}" for kind in ("E10", "E11", "E13") for how in (*_WITH_DIABETES.values(), "621")), "N90.4", "I69.359", "I69.351", "I69.354", "M33.13", *(joined for _one, _other, joined, _dropped in _BOTH)):
            self._remember(book, code)
        for word, code in {**_IN_NOTES, **catalog.SURE, "pso": "L40.9"}.items():
            self._remember(book, code)
            self._words[word] = _entry("@" + group if (group := book.groups[book.row[code]]) and code != "L03.019" else code)
        for name in book.english:               # 「Ehlers-Danlos syndrome」也有人只寫人名
            if (found := _PEOPLE.match(name)) and (entry := self._bags.get(words.bag(found[0]))):
                self._words.setdefault(words.latin(found[1]).strip(), entry)
        #: 正式名稱表裡的縮寫屬於哪一科：取消勾選那一科時就不認
        self._owners = {name.lower(): owner for owner, tables in ((specialty.SKIN, (catalog.ALIASES,)), (specialty.GENERAL, (general.MEANS, general.ALIASES)))
                        for table in tables for names in table.values() for name in names.split("、") if _is_short(name)}
        self._short = {one.name: one.codes for one in book.more_short if one.name not in specialty.NOT_IN_NOTES} | catalog.SHORT
        for code in (*(code for codes in self._short.values() for code in codes), *shorthand.codes(), *places.ORGAN_CODES, *places.CODES, *_PAST.values(), "M33.90", "I35.0", "I25.10", "C44.99", *context.CODES, *(code for code in book.codes if code.startswith(("C44.13", "E10.")))):
            self._remember(book, code)
        self._grouped = {vague: key for vague, _codes, key in self._unsited}
        self._settled = {code: _entry("@" + group if (group := book.groups[book.row[code]]) else code) for code in context.CODES}
        self._maybe = self._less_sure(book)
        self._narrow = narrow.Narrower(book, self._names)
        self._benign: frozenset[str] = frozenset()
        self._turns = self._turning(book)
        self._parts_of_names = frozenset(part for table in (self._bags, self._maybe) for name in table if " " in name and name.isascii() for part in name.split() if len(part) > 2)
        self._official_text(book)
        # 拼錯時拿來比對的字，照第一個字母分
        self._vocabulary = {words.root(part) for text in (*self._words, *self._bags) if text.isascii() for part in text.split()}
        self._vocabulary.update(part for line in book.latin_text for part in line.split())
        self._skin_words: dict[str, list[str]] = {}
        self._letters = {name.lower() for name in (*self._short, *catalog.SHORT)}            # 「sclaes」是 scales，不是 SCLE
        for part in sorted({part for table in (self._words, self._bags) for text, entry in table.items() if entry.skin and text.isascii()
                            for part in text.split() if len(part) > 4 and part not in self._letters}):
            self._skin_words.setdefault(part[0], []).append(part)
        self._guesses: dict[str, str] = {}
        self._skin_roots = {words.root(part) for parts in self._skin_words.values() for part in parts}
        self._by_length: dict[tuple[str, int], list[str]] = {}
        whole = {part for line in book.latin_text for part in line.split() if len(part) > 5 and part.isalpha()}
        used = {part for table in (self._words, self._bags) for text in table if text.isascii() for part in text.split() if len(part) > 5 and part.isalpha()}
        for part in sorted(used | {part for part in whole if words.root(part) in used}):
            self._by_length.setdefault((part[0], len(part)), []).append(part)
        self._second_guesses: dict[str, tuple[str, ...]] = {}
        #: 兩個字的皮膚科病名：一個字 → 會和它一起出現的字（「tinea curis」只可能是 cruris）
        self._partners: dict[str, set[str]] = {}
        for table in (self._words, self._bags):
            for text, entry in table.items():
                if entry.skin and text.isascii() and len(pair := text.split()) == 2:
                    for one, other in (pair, pair[::-1]):
                        if _LATIN_WORD.search(other):
                            self._partners.setdefault(words.root(one), set()).add(words.root(other))

    # ── 字典 ──
    def _vague(self, code: str) -> bool:
        """「未明示」的代碼。B02.29、C44.619 也是 9 結尾，但寫得很明確。"""
        return code.endswith("9") and (len(code) == 5 or code in self._unspecified) or code in ("Q85.00", "L89.90")

    @staticmethod
    def _rough(code: str, text: str = "") -> bool:
        """「皮膚癌」「皮膚型狼瘡」：旁邊寫了是哪一種時就用那一種。"""
        return code == "L93.0" and not re.search("DLE|discoid|圓盤", text, re.I) or code[:3] == "C44" and code[5:6] == "0"

    def _another_one(self, one: Finding, others: Sequence[str]) -> bool:
        """和同一類的那幾個是不同的病或不同的部位；只是寫得比較籠統的不算。"""
        def loose(code: str, text: str = "") -> bool:
            return self._vague(code) or code in self._no_site and any(other[:5] == code[:5] for other in (*others, one.code) if other != code) or code in ("L50.8", "L20.89", "L72.3") or self._rough(code, text)
        same = [code for code in others if code[:3] == one.code[:3]]
        if one.code[0] in "ST" and one.code in self._hurts:        # 兩處外傷：左膝、右膝
            return bool(same) and one.code not in same and not injuries.repeats(one.code, same)
        return bool(same) and one.code[:3] != "L27" and one.code not in same and all(not loose(one.code, one.text) and not loose(code) or one.code[:3] == "C44" == code[:3] and one.code[5:6] != code[5:6] and "0" not in (one.code[5:6], code[5:6]) for code in same)

    def _family(self, entry: _Entry) -> str:
        return self._members[entry.code[1:]][0].code[:3] if entry.code[0] == "@" else entry.code[:3]

    def _remember(self, book: Book, code: str) -> None:
        if _NO_SITE.search(book.english[book.row[code]]):
            self._no_site.add(code)
        if "nspecified" in book.english[book.row[code]]:
            self._unspecified.add(code)
        self._names[code] = book.chinese[book.row[code]]

    def _add(self, code: str, names: Iterable[str]) -> None:
        for name in names:
            if "/" in name and name.isascii():
                self._slashed.add(words.latin(name).strip())
            key = words.clean(name) if not name.isascii() else words.latin(name).strip()
            for word in (key, f"{key}ncer") if key.endswith(" ca") else (key,):              # lung ca = lung cancer
                if len(word) > 1 and word not in _NEVER:
                    self._words.setdefault(word, _entry(code))
                    if word.isascii() and (len(word.split()[0]) > 1 or " " not in word):      # 「S-colon cancer」和「colon cancer s/p op」的字一樣
                        self._bags.setdefault(words.key(word.split()), self._words[word])

    def _learn(self, book: Book, aliases: dict[str, str], symptoms: bool = False) -> None:
        for prefixes, text in aliases.items():
            if prefixes == "C" or _NOT_DIAGNOSES.match(prefixes):
                if not symptoms:
                    continue
                self._symptoms.update(name.lower() for name in text.split("、"))          # 咳血、尿失禁：寫在診斷欄才算診斷
            if prefixes in book.row and (group := book.groups[book.row[prefixes]]):               # 要看部位的那幾種
                self._add("@" + group, text.split("、"))
                continue
            usual = self._usual(book, [n for n in book.under(prefixes) if not book.groups[n]])
            names = text.split("、")
            listed = [book.by_term.get(words.bag(name), "") if name.isascii() and name.lower() not in general.NOT_FROM_INDEX else "" for name in names]
            listed = [code if code.startswith(tuple(prefixes.split())) else "" for code in listed]      # 同一類裡索引挑的比較準
            for name, code in zip(names, listed, strict=True):
                if code := code or next(filter(None, listed), usual):
                    self._remember(book, code)
                    self._add(code, (name,))

    def _usual(self, book: Book, rows: Sequence[int]) -> str:
        """病歷只寫了病名、沒寫細節時用哪一個：常用的，再來是「未明示」的。"""
        def order(n: int) -> tuple:
            english = book.english[n]
            return (self._common.get(book.codes[n], 999), bool(_WORSE.search(english)), "nspecified" not in english, len(re.findall(r"\bwith\b", english)),
                    -english.count("nspecified"), len(english), book.codes[n])
        return book.codes[min(rows, key=order)] if rows else ""

    def _learn_more(self, book: Book) -> None:
        """公開疾病名稱資料的同義詞、中文說法、縮寫；前面已經有的一律不動。"""
        for one in (one for part in (book.more_english, book.more_chinese, book.more_short) for one in part if one.sure):
            code = one.codes[0]
            if not _NOT_DIAGNOSES.match(code) and not book.groups[book.row[code]]:
                self._remember(book, code)
                if not one.name.isascii():
                    self._words.setdefault(words.clean(one.name), _entry(code))
                elif " " not in one.name:
                    self._words.setdefault(one.name.lower(), _entry(code))
                elif one.name.count(" ") < _LONGEST:
                    self._bags.setdefault(words.key(one.name.split()), _entry(code))

    def _less_sure(self, book: Book) -> dict[str, _Entry]:
        """只有一個公開來源的病名：讀到時列成「不確定」。"""
        maybe: dict[str, _Entry] = {}
        for one in (*book.more_english, *book.more_chinese):
            code = one.codes[0]
            if one.sure or _NOT_DIAGNOSES.match(code) or book.groups[book.row[code]]:
                continue
            key = words.key(one.name.split()) if one.name.isascii() else words.clean(one.name)
            if (one.name.count(" ") < _LONGEST and (" " in one.name or len(one.name) > 7) and not _ONLY_GRADE.fullmatch(one.name) if one.name.isascii() else len(key) > 2) and key not in self._bags and key not in self._words:
                self._remember(book, code)
                maybe.setdefault(key, _entry(code))
        return maybe

    def _turning(self, book: Book) -> dict[str, set[str]]:
        """哪些字接在一般的病名旁邊，就變成另一類的病（heat + stroke、larynx + abscess）：病名和那個字的開頭 → 哪幾類。"""
        turns: dict[str, set[str]] = {}
        heads = {bag: self._family(entry) for bag, entry in self._bags.items() if " " not in bag}
        for bag, code in book.by_term.items():
            parts = bag.split()
            if 1 < len(parts) < 4:
                for head in parts:
                    if head in heads:
                        for part in parts:
                            if part != head and len(part) > 3 and part not in _PLAIN:
                                turns.setdefault(f"{head} {part[:5]}", set()).add(code[:3])
        self._benign = frozenset(pair for pair, families in turns.items() if families == {heads[pair.split()[0]]})
        return {pair: families for pair, families in turns.items() if heads[pair.split()[0]] not in families}

    def _another(self, clause: str, terms: Sequence[tuple[int, int, _Entry]], n: int, code: str) -> bool:
        """只認得一個較長病名的一部分，沒認出來的那個字其實讓它變成別的病：寧可問，不要給錯的。"""
        start, end, _entry = terms[n]
        before, after = clause[terms[n - 1][1] if n else 0:start], clause[end:terms[n + 1][0] if n + 1 < len(terms) else len(clause)]
        if not clause[start:end].isascii():
            return self._another_chinese(before, clause[start:end], after, code)
        head = words.bag(clause[start:end])
        near = [*re.findall(r"([A-Za-z]{4,})[\s\-]*$", before), *re.findall(r"^\s*(?:-|of(?: the)?)\s+([A-Za-z]{4,})", after)]
        in_front = len(re.findall(r"([A-Za-z]{3,})(?:'s)?[\s\-]+$", before))
        beside = [*re.findall(r"([A-Za-z]{3,})(?:'s)?[\s\-]+$", before), *re.findall(r"^[\s\-]+([A-Za-z]{3,})", after)]
        if " " not in head and any(part.lower() != "multiple" and not sites.from_english(part.lower()) and code[:3] not in self._turns.get(f"{head} {words.root(part.lower())[:5]}", {code[:3]}) for part in near):
            return True
        for side, part in enumerate(beside):
            part = re.sub(r"is(?=ed$)", "iz", part.lower())
            root = words.root(part)
            if side >= in_front and not _ORDINARY_AFTER.isdisjoint((part.lower(), root)) or side < in_front and _entry.skin and part.lower() in _ORDINARY_BEFORE_SKIN:
                continue
            if root in self._parts_of_names and root not in _ORDINARY_NEAR and part.lower() not in _ORDINARY_NEAR and not sites.from_english(part.lower() + " bilateral") and f"{head} {root[:5]}" not in self._benign:
                return True
        return False

    def _another_chinese(self, before: str, written: str, after: str, code: str) -> bool:
        """「類肉瘤」「破傷風」「貧血痣」「淋巴瘤樣丘疹病」：前後緊接的字說明是另一個病。"""
        if written[0] in "性樣型狀":                             # 「日光性小痣」不是「性小痣」
            before, written = before + written[0], written[1:]
            if _ORDINARY_ADJECTIVE.search(before):
                return False
        run = re.search(r"[A-Za-z0-9一-鿿]*$", before)
        front = run[0] if run else ""
        if _TURNS_INTO.match(after) or front[-1:] in tuple("類副假偽") or front[-1:].isascii() and front[-1:].isalnum():
            return True
        if front[-1:] in tuple("性樣型狀氏") and not _ORDINARY_ADJECTIVE.search(front):
            return True
        if front[-1:] in tuple("及或與和伴有為是"):
            return False
        word = words.clean(written)
        for size in (2, 1):
            if len(front) >= size and (families := self._families(words.clean(front[-size:]) + word)):
                return code[:3] not in families
        return False

    def _families(self, phrase: str) -> set[str]:
        """官方中文名稱裡有這幾個字的，是哪幾類。"""
        found, at = set(), self._corpus.find(phrase)
        while at >= 0 and len(found) < 40:
            found.add(self._corpus_codes[bisect_right(self._corpus_starts, at) - 1])
            at = self._corpus.find(phrase, self._corpus.find("\n", at))
        return found

    def _official_text(self, book: Book) -> None:
        """官方中文名稱全部接成一串，讀病歷時查「前面多一個字是不是別的病」。外傷、狀態的不用。"""
        rows = {name: code[:3] for code, name in ((code, chinese) for source in (zip(book.codes, book.chinese, strict=True), ((code, chinese) for code, _english, chinese in book.heading_names()))
                                                  for code, chinese in source) if code[0] in "ABCDEFGHIJKLMNOPQ" and len(code) < 7}
        names = words.chinese("\n".join(rows)).split("\n")
        self._corpus, self._corpus_codes = "\n".join(names), list(rows.values())
        self._corpus_starts = list(accumulate((len(name) + 1 for name in names[:-1]), initial=0))

    def _official(self, book: Book) -> None:
        """官方中英文名稱，加上分類的名稱（L40 Psoriasis → 未明示的那個）。"""
        for n, code in enumerate(book.codes):
            if _NOT_DIAGNOSES.match(code) or book.groups[n] or len(code) > 6:
                continue
            english = book.english[n]
            plain = re.sub(r",? unspecified(?: organism)?$", "", english)
            names = {plain, re.sub(r"\s*[\[(][^\])]*[\])]", "", plain)}
            if any(len(name.split()) <= _LONGEST for name in names):
                self._remember(book, code)
                self._add(code, (*(name for name in names if words.bag(name) not in self._known), *_chinese_names(book.chinese[n])))
        for code, english, chinese in book.heading_names():
            if not _NOT_DIAGNOSES.match(code) and len(code) < 6 and len(english.split()) <= _LONGEST:
                usual = self._usual(book, [n for n in book.under(code) if not book.groups[n]])
                if usual:
                    self._remember(book, usual)
                    names = (english, re.sub(r"\s*[\[(][^\])]*[\])]", "", english))
                    self._add(usual, (*(name for name in names if words.bag(name) not in self._known), chinese))

    def names(self, codes: Sequence[str], book: Book | None = None) -> dict[str, str]:
        """這些代碼的正式中文名稱；查不到的是空字串。病歷很少寫到的代碼要從整本查，沒給 `book` 就重新打開。"""
        if not all(code in self._names for code in codes):
            book = book or Book()
            self._names.update({code: book.chinese[book.row[code]] if code in book.row else "" for code in codes})
        return {"": ""} | {code: self._names[code] for code in codes}

    def _spelled(self, word: str) -> str:
        """拼錯的皮膚科病名改成對的；不是很像就不動。"""
        root = words.root(word)
        if len(word) < 5 or word in _ORDINARY or not word.isalpha() or root in self._vocabulary or word in self._vocabulary:
            return root
        if word not in self._guesses:
            nearest = self._respelled(word)         # 只差一個字母的是別科的病（hyperthyyroidism）：不可以改成比較不像的皮膚科病名
            if len(nearest) > 1 or any(words.root(one) not in self._skin_roots for one in nearest):
                self._guesses[word] = root
                return root
            if nearest:                             # 只差一個字母的只有這一個
                self._guesses[word] = words.root(nearest[0])
                return self._guesses[word]
            near = [one for one in self._skin_words.get(word[0], ()) if abs(len(one) - len(word)) < 3]
            self._guesses[word] = next(iter(difflib.get_close_matches(word, near, 1, 0.9 if len(word) < 7 else 0.84)), root)
            self._guesses[word] = words.root(self._guesses[word])
        return self._guesses[word]

    def _respelled(self, word: str) -> tuple[str, ...]:
        """病名多打、少打、打錯、打反一個字母：可能是哪幾個字。其他科的結果只拿來列「不確定」。"""
        if len(word) < 7 or not word.isalpha() or word in _ORDINARY or word in self._vocabulary or words.root(word) in self._vocabulary:
            return ()
        if word not in self._second_guesses:
            self._second_guesses[word] = tuple({words.root(one): one for size in (len(word) - 1, len(word), len(word) + 1)
                                                for one in self._by_length.get((word[0], size), ()) if _one_off(word, one)}.values())[:3]
        return self._second_guesses[word]

    def _paired(self, word: str, beside: Iterable[str]) -> str:
        """拼錯的字旁邊是病名的另一半：只差一個字母的只有一個，就是那一個。"""
        if len(word) < 4 or not word.isalpha() or word in _ORDINARY or word in self._vocabulary or words.root(word) in self._vocabulary:
            return ""
        near = {one for other in beside for one in self._partners.get(other, ()) if one[0] == word[0] and _one_off(word, one)}
        return near.pop() if len(near) == 1 else ""

    def _apart(self, written: str) -> bool:
        """「acne/rosacea」是兩個病：斜線兩邊各自都認得，而且不是同一類。"""
        found = [self._words.get(words.latin(part).strip()) or self._bags.get(words.bag(part)) for part in re.split(r"[/+]", written)]
        return all(found) and len({one.code[:3] for one in found if one}) > 1

    # ── 讀病歷 ──
    def _terms(self, clause: str) -> list[tuple[int, int, _Entry]]:
        """這一句裡的診斷：（從哪裡, 到哪裡, 是什麼）；長的優先。"""
        found: list[tuple[int, int, _Entry]] = []
        lower = "".join(unicodedata.normalize("NFKD", c)[0] if "À" <= c <= "ɏ" else c for c in clause).lower()      # Sjögren → sjogren
        lower = re.sub(r"(?<=[a-z])['’`]s\b", "  ", lower)                                                          # Wilson's → wilson
        lower = re.sub(r"(?<=[a-z]{4})is(?=ed\b|ation\b)", "iz", lower)                                               # 英式拼法 generalised
        for match in _SPECIFIC.finditer(clause):
            stage = _CKD[str("一二三四五".index(match[3]) + 1)] if match[3] else _CKD.get(match[1].lower() + (match[2] or "").lower()) or _CKD[match[1].lower()]
            if stage in self._names:
                found.append((match.start(), match.end(), _Entry(stage, False)))
        for match in _HEPATITIS.finditer(clause):
            found.append((match.start(), match.end(), _Entry("B18.1" if match[1].upper() == "B" else "B18.2", False)))
        if alone := _ALONE.match(clause):
            found.append((alone.start(1), alone.end(1), _entry(_ONE_CHARACTER[alone[1]])))
        spans = [(m.start(), m.end()) for m in _WORD.finditer(phrases.without_item_numbers(lower))]     # 「1. DM type 2」的 1 不是第一型
        roots = [self._spelled(lower[a:b]) for a, b in spans]
        for n, (a, b) in enumerate(spans):
            if roots[n] not in self._vocabulary and (better := self._paired(lower[a:b], (*roots[max(n - 1, 0):n], *roots[n + 1:n + 2]))):
                roots[n] = better
        n = 0
        while n < len(spans):
            for size in range(min(_LONGEST, len(spans) - n), 0, -1):
                start, end = spans[n][0], spans[n + size - 1][1]
                text = " ".join(lower[a:b] for a, b in spans[n:n + size])
                entry = self._words.get(text) or (self._words.get(text.removesuffix("s")) if len(text) > 4 or clause[end - 1] == "s" and clause[start:end - 1].isupper() else None) or self._words.get(text.replace(" s ", " "))
                if not entry:                                   # 單複數、英式拼法、拼錯的字
                    entry = self._words.get(" ".join(roots[n:n + size]))
                if not entry and words.STOP.isdisjoint((roots[n], roots[n + size - 1])):
                    parts = roots[n:n + size] if len({*roots[n:n + size]}) == size else ()         # 「tinea pedis and tinea cruris」是兩個病
                    entry = self._bags.get(words.key(parts)) or (self._bags.get(words.key(words.spelled_out(parts))) if size > 1 and not words.SHORT.keys().isdisjoint(parts) else None)
                written = clause[start:end]
                if entry and size == 1 and roots[n] in self._letters and text not in self._words and text.removesuffix("s") not in self._words:       # 「sclaes」是 scales，不是 SCLE
                    entry = None
                if entry and " and " in text and text not in self._words and n + size < len(spans) and (
                        _ADJECTIVE.search(text) or lower[end:spans[n + size][0]].isspace() and self._bags.get(words.key(roots[n + size - 1:n + size + 1]))):       # 「asthma and allergic rhinitis」「hypertension and heart failure」
                    entry = None
                if entry and size > 1 and text not in self._slashed and re.search(r"[/+]", written) and self._apart(written):
                    entry = None
                if entry and size > 2 and " and " in text and text not in self._words and self._apart(re.sub(r"^with ", "", text).replace(" and ", "/")):       # 「with asthma and allergic rhinitis」
                    entry = None
                if entry and not re.search(r"[,;:()\n]| / ", _QUALIFIER.sub(" ", written)) and (len(text) > 2 or text == "dm" or written.isupper() or written == "Af"):
                    found.append((start, end, entry))
                    n += size - 1
                    break
            n += 1
        for run in places.HAN.finditer(clause):                         # 長的優先：「雙手汗皰疹」是汗皰疹，不是手汗
            text, taken = run[0], [False] * len(run[0])
            for size in range(min(_LONGEST * 2, len(text)), 1, -1):
                for at in range(len(text) - size + 1):
                    if not any(taken[at:at + size]) and (entry := self._words.get(words.clean(text[at:at + size]))) and not (text[at:at + size] == "色斑" and text[at - 1:at] in _COLOURS):
                        found.append((run.start() + at, run.start() + at + size, entry))
                        taken[at:at + size] = [True] * size
        found = [one for one in found if not re.match(r"(?:'s)?\s+signs?\b", clause[one[1]:], re.I)]                        # 「Darier sign(+)」不是 Darier 病
        found = [one for one in found if not (clause[one[0]:one[1]].lower() in ("fever sore", "fever & sore", "fever and sore", "fever, sore", "fever/sore") and re.match(r"\s*throat", clause[one[1]:], re.I))
                 and not (clause[one[0]:one[1]].lower() in _UPPER and not clause[one[0]:one[1]].rstrip("s").isupper())]
        found = [one for one in found if not (clause[one[0]:one[1]] == "肉瘤" and clause[one[0] - 1:one[0]] == "小")]      # 「全身小肉瘤」是軟軟的小顆粒
        found = [one for one in found if clause[one[1] - 1:one[1]] != "水" or clause[one[1]:one[1] + 1] not in ("泡", "皰", "疱")]          # 「左胸水泡」不是胸水
        found = [one for one in found if one[2].code[:3] != "Q70" or _WEBBED.search(clause[one[0]:one[1]])]             # 「finger webs」是指縫，不是併指
        found = [one for one in found if clause[one[0]:one[1]].lower() not in _ONLY_CAUSES and not _VOLUME.fullmatch(clause[one[0]:one[1]])]
        found.sort(key=lambda one: (one[0], -one[1]))
        kept: list[tuple[int, int, _Entry]] = []
        for one in found:
            if not kept or one[0] >= kept[-1][1]:
                kept.append(one)
        return kept

    def _guessed(self, clause: str) -> Iterable[tuple[int, int, _Entry, bool]]:
        """只有一個公開來源的病名，還有拼錯一個字母的（最後一項是 True）。"""
        lower = clause.lower()
        spans = [(m.start(), m.end()) for m in _WORD.finditer(phrases.without_item_numbers(lower))]
        again = [self._respelled(lower[a:b]) for a, b in spans]
        for choice in range(max((len(one) for one in again), default=0) or 1):          # 像兩個不同的字時，兩種都試
            roots = [new[min(choice, len(new) - 1)] if new else self._spelled(lower[a:b]) for new, (a, b) in zip(again, spans, strict=True)]
            n = 0
            while n < len(spans):
                for size in range(min(_LONGEST, len(spans) - n), 0, -1):
                    start, end = spans[n][0], spans[n + size - 1][1]
                    if len({*roots[n:n + size]}) < size:
                        continue
                    key, changed = words.key(roots[n:n + size]), any(again[n:n + size])
                    entry = self._maybe.get(key) or (self._bags.get(key) or self._words.get(" ".join(roots[n:n + size])) if changed else None)
                    if entry and " " in entry.code:                 # 有好幾種意思的，這裡只列第一種
                        entry = _entry(entry.code.split()[0])
                    if entry and entry.code[0] == "@":
                        placed = places.chosen(entry.code[1:], self._members[entry.code[1:]], clause)
                        entry = _entry(placed) if placed else None
                    if entry and not re.search(r"[,;:()\n]| / ", clause[start:end]) and not _VOLUME.fullmatch(clause[start:end]):
                        yield start, end, entry, changed
                        n += size - 1
                        break
                n += 1
        for run in places.HAN.finditer(clause):
            text, at = run[0], 0
            while at < len(text):
                size = next((size for size in range(min(_LONGEST * 2, len(text) - at), 2, -1) if words.clean(text[at:at + size]) in self._maybe), 0)
                if size:
                    yield run.start() + at, run.start() + at + size, self._maybe[words.clean(text[at:at + size])], False
                at += size or 1

    @staticmethod
    def _beside(clause: str, terms: Sequence[tuple[int, int, _Entry]], n: int) -> str:
        """一句裡有好幾個病（「AK on nose, BCC on forehead」）：部位只看說這個病的那一段；那一段沒寫部位才看整句。"""
        if len(terms) < 2:
            return clause

        def cut(m: int) -> int:                                    # 第 m 個和下一個之間，從哪裡開始算下一個的
            marks = list(phrases.BETWEEN.finditer(clause, terms[m][1], terms[m + 1][0]))
            return marks[-1].end() if marks else terms[m + 1][0]
        own = clause[cut(n - 1) if n else 0:cut(n) if n + 1 < len(terms) else len(clause)]
        return own if places.mentioned(own) else clause

    @staticmethod
    def _listed_places(clause: str, at: int, stop: int) -> list[str]:
        """病名後面一處一處列出來的部位；碰到不是部位的字就停。緊接著下一個病名的那個部位是下一個病的。"""
        parts: list[str] = []
        while (m := _NEXT_PLACE.match(clause[:stop], at)) and m.end() > at and places.only_places(m[1]) and not (m.end() == stop < len(clause)):
            parts.append(m[1])
            at = m.end()
        return parts

    @staticmethod
    def _around(clause: str, terms: Sequence[tuple[int, int, _Entry]], n: int) -> str:
        """這個診斷旁邊、說的是它的文字：前後到標點或下一個診斷為止；後面只寫左右、分期的小段也算。"""
        start, end, _entry = terms[n]
        before = phrases.BETWEEN.split(clause[terms[n - 1][1] if n else 0:start])[-1]
        first, *rest = phrases.BETWEEN.split(clause[end:terms[n + 1][0] if n + 1 < len(terms) else len(clause)])
        if not rest and n + 1 < len(terms) and first.strip():       # 「CTS right knee OA」：中間的字不知道是說哪一個
            first = ""
        while rest and narrow.only_details(rest[0]) and (len(rest) > 1 or n + 1 == len(terms)):
            first += " " + rest.pop(0)
        return f"{before} {clause[start:end]} {first}"

    def _by_hand(self, written: str, ticked: Sequence[str], stated: bool) -> list[str]:
        """人工整理的縮寫在勾選的科別裡的意思。"""
        return shorthand.meanings(written, ticked) if stated or len(written) > 2 and written not in specialty.NOT_IN_NOTES else []

    def _meanings(self, clause: str, written: str, end: int, ticked: Sequence[str], stated: bool) -> tuple[list[str], bool]:
        """縮寫在勾選的科別裡有哪些意思、能不能當成確定的。"""
        ours = catalog.SHORT.get(written)
        if (by_hand := self._by_hand(written, ticked, stated)) and not re.match(r"\s*[:=]?\s*\d", clause[end:]):
            # 正式名稱表也認得的（AD 是異位性皮膚炎），那個意思一起列，皮膚科的在前面
            named = entry.code.split() if written.isupper() and (entry := self._words.get(written.lower())) and self._owners.get(written.lower(), ticked[0]) in ticked else []
            codes = list(dict.fromkeys((*(ours or ()), *named, *by_hand)))
            return sorted(codes, key=lambda code: specialty.SKIN not in specialty.of(code) or specialty.SKIN not in ticked), stated and len(codes) == 1
        if (written in specialty.NOT_IN_NOTES or len(written) == 2 and not ours) and not stated or re.match(r"\s*[:=]?\s*\d", clause[end:]):
            return [], False
        codes = specialty.wanted(ours or self._short[written], ticked if ours else [name for name in ticked if name != specialty.GENERAL])
        if ours and codes:                      # 我們自己整理的：有一種意思用得到，就把每一種都列出來
            codes = list(dict.fromkeys((*codes, *ours)))
        return codes, stated and len(codes) == 1 and specialty.SKIN in specialty.of(codes[0])

    def _clause(self, clause: str, ticked: Sequence[str] = specialty.DEFAULT, listed: bool = False, this_year: int = 0, assessed: bool = False, first: bool = False, gone: list[str] | None = None, genital: bool = False, settled: Mapping[str, str] = _NOTHING, drained: bool = False) -> Iterable[Finding]:
        """一句話裡的診斷。`listed`：「A: 1. … 2. …」這一串診斷裡的一項。`assessed`：處置欄裡、「P:」之前的，單獨一個病名就是診斷。`first`：病史欄的一句。`gone`：寫著已經好了的，加進這裡。`settled`：這份病歷裡已經說明是哪一種意思的縮寫。`drained`：這一次有切開引流。"""
        listed = bool(phrases.LABEL.match(clause)) or listed
        past = _PAST_LIST.match(clause)                             # 「PH: AS」：是診斷，但縮寫還是要問；「PH:」本身不是肺高壓
        body = past.end() if past else 0

        def stated(start: int, end: int) -> bool:
            before = clause[:start]                                 # 「buttock abscess」：前面只寫部位也算
            listing = next((m.end() for m in reversed(list(_COMMA.finditer(clause, 0, start)))), 0) if clause[start:end].lower() in _LEADS and terms and terms[0][0] < start and _BEFORE_ALONE.fullmatch(clause[:terms[0][0]]) else 0
            before = before[listing:]                               # 「plantar wart R, callus L」：接在另一個診斷後面的
            place = _NEXT_WORD.match(clause, end)                   # 「SK face, nevus back」
            return listed or assessed and bool((_AFTER_ALONE.match(clause, end) or _TREATED.match(clause, end) or place and places.mentioned(place[1])) and (
                _BEFORE_ALONE.fullmatch(before) or len(before.split()) < 4 and not re.search(r"[,，;；:：()]", before) and places.mentioned(before)))

        def shown(start: int, end: int) -> bool:                    # 縮寫：病理報告裡的、寫「confirmed」的也確定是在說診斷
            return stated(start, end) or first and bool(_BEFORE_ALONE.fullmatch(clause[:start]) and _AFTER_ALONE.match(clause, end)) or bool(_CONFIRMED.match(clause, end) or phrases.PATHOLOGY.match(clause))
        terms = [one for one in self._terms(clause) if one[0] >= body]
        hurt = {(one.start, one.end): one for one in injuries.find(clause) if one.start >= body and not any(
            a <= one.start and one.end <= b and b - a > one.end - one.start and entry.code[0] not in "ST" and (entry.code[0] != "@" or entry.code[1] in "abcdefghijklmnop") for a, b, entry in terms)}
        if hurt:                                                    # 外傷有自己的規則，不從病名表找
            terms = sorted([*(one for one in terms if not any(one[0] < b and a < one[1] for a, b in hurt)), *((a, b, _INJURY) for a, b in hurt)], key=lambda one: one[0])
        clear = [(m.start(), m.end(), self._settled[settled[m[0]]]) for m in _ABBREVIATION.finditer(clause, body) if settled.get(m[0])] if settled else []
        clear = [one for one in clear if not any(a <= one[0] and one[1] <= b and b - a > one[1] - one[0] for a, b, _entry in terms)]
        terms = sorted([*(one for one in terms if not any(one[0] < b and a < one[1] for a, b, _entry in clear)), *clear], key=lambda one: one[0])
        known = {(a, b) for a, b, _entry in clear}
        unsure_at = phrases.Doubt(clause, terms).at

        def by_hand(start: int, end: int) -> bool:
            """正式名稱表也認得同一個縮寫時，兩種意思都要列；是更長的病名的一部分時不算。"""
            return bool(self._by_hand(clause[start:end], ticked, bool(past) or shown(start, end) or unsure_at(start, end))) and not any(
                a <= start and end <= b and (b - a > end - start or entry.code[0] == "@") for a, b, entry in terms)

        short = [(m.start(), m.end()) for m in _ABBREVIATION.finditer(clause, body)
                 if sum(c.isupper() for c in m[0]) > 1 and (m[0] in self._short or shorthand.meanings(m[0], ticked))]
        short += [(m.start(), m.end()) for m in _ABBREVIATION.finditer(clause, body) if (m.start(), m.end()) not in short and phrases.only_meaning(clause, m.start(), m.end())]
        short = [(a, b) for a, b in short if (a, b) not in known]
        short = [(a, b) for a, b in short if clause[a:b] in catalog.SHORT or phrases.only_meaning(clause, a, b) or by_hand(a, b)
                 or clause[a:b] in self._short and not any(start < b and a < end for start, end, _entry in terms)]
        short = [(a, b) for a, b in short if settled.get(clause[a:b]) != "" and not any(start <= a and b <= end and end - start > b - a for start, end, _entry in terms)]
        terms = [(start, end, entry) for start, end, entry in terms if (start, end) not in short]
        guesses = list(self._guessed(clause))
        misspelled = [(a, b) for a, b, _entry, changed in guesses if changed]           # 「diabtic neuropathy」：只認得 neuropathy，也不能確定
        longer = [(a, b, entry) for a, b, entry, changed in guesses if not changed]             # 較長的病名雖然只有一個來源，也比裡面那半個病名準
        terms = [(start, end, entry) for start, end, entry in terms
                 if not any(a <= start and end <= b and b - a > end - start and self._family(guess) != self._family(entry) for a, b, guess in longer)]
        guessed = [(a, b, entry) for a, b, entry, _changed in dict.fromkeys(guesses)
                   if not any(start < b and a < end and (end - start >= b - a or found.code[:3] == entry.code[:3]) for start, end, found in terms)]
        every = sorted([*terms, *((a, b, _Entry("", False)) for a, b in short), *guessed], key=lambda one: (one[0], -one[1]))
        states = phrases.refused(clause, every, this_year)
        state = {(start, end): states.get(n, "") for n, (start, end, _entry) in enumerate(every)}

        for start, end in short:
            written, doubt = clause[start:end], state[start, end].replace(TOLD, DOUBTFUL)
            if doubt == PAST and gone is not None:
                gone.append(written)
            if only := phrases.only_meaning(clause, start, end):
                codes, certain = [only], True
            else:
                codes, certain = self._meanings(clause, written, end, ticked, bool(past) or shown(start, end) or unsure_at(start, end))
                certain = certain and (shown(start, end) or unsure_at(start, end))
            if doubt == SKIP or phrases.abbreviation_of_something_else(clause, start, end):
                continue
            where = self._beside(clause, every, next(n for n, one in enumerate(every) if one[:2] == (start, end)))
            for code in codes:
                if (group := self._grouped.get(code)) and (placed := places.chosen(group, self._members[group], where)):         # 「IDN, nose」
                    code = placed
                yield Finding(code, self._names[code], written, specialty.SKIN in specialty.of(code), unsure_at(start, end), doubt=doubt.replace(PAST, DOUBTFUL) or ("" if certain else DOUBTFUL),
                              quote=_quote(clause, start, end))
        for start, end, entry in guessed:
            if state[start, end] != SKIP:
                yield Finding(entry.code, self._names[entry.code], clause[start:end], entry.skin, unsure_at(start, end), doubt=state[start, end].replace(PAST, DOUBTFUL).replace(TOLD, DOUBTFUL) or DOUBTFUL,
                              quote=_quote(clause, start, end))
        for n, (start, end, entry) in enumerate(terms):
            doubt = state[start, end]
            if entry is _INJURY:
                yield from () if injuries.years_ago(clause, hurt[start, end], this_year) else self._hurt(clause, hurt[start, end], doubt, first, assessed or listed or bool(phrases.NUMBERED.match(clause)), unsure_at(start, end))
                continue
            over = doubt == TOLD or doubt == PAST and bool(_ACUTE.match(entry.code))
            doubt = doubt.replace(TOLD, DOUBTFUL)
            if clause[start:end].lower() == "g6pd" and not (past or shown(start, end)):       # 「Dapsone after G6PD」說的是檢查
                continue
            if doubt == SKIP or clause[start:end].lower().replace("-", " ") in _ONLY_CAUSES or clause[start:end].lower() in _TESTS and _FINE.match(clause, end):
                continue
            if not doubt and (clause[start:end].lower() in _TESTS or not entry.skin and entry.code[:2] not in ("I1", "E1", "E7") and phrases.followed(clause, start) or not entry.skin and phrases.monitored(clause, start)):
                doubt = DOUBTFUL
            if not doubt and any(a <= start and end <= b and b - a > end - start for a, b in misspelled):
                doubt = DOUBTFUL
            unsure = unsure_at(start, end)
            written = clause[start:end]
            if doubt == PAST and gone is not None:
                gone.append(entry.code)
            if not doubt and written.lower() == "dermatitis" and _LOOKS_LIKE.search(clause[:start]):
                doubt = DOUBTFUL
            if (owner := self._owners.get(written.lower())) and owner not in ticked:
                continue
            if re.match(r"\s*[:=]?\s*\d(?!\d*(?:\.\d+)?\s*\+?\s*(?:y|mo|wk|week|年|個月|[cm]m\b(?!\s*Hg)|[x×*]\s*\d))", clause[end:], re.I) and len(written) == 2 and (start, end) not in known:       # 「BP 130/80」「PR: 80」
                continue
            if len(written) < 4 and written.isupper() and not ((start, end) in known and phrases.steady(clause, end)) and phrases.abbreviation_of_something_else(clause, start, end):
                continue
            numbered = bool(phrases.NUMBERED.match(clause))
            looks = not {written.lower(), written.lower().removesuffix("s")}.isdisjoint(self._symptoms)
            if written == "白斑" and _LIGHT.search(clause):            # 「白斑 照光中」是白斑症，不是在描述顏色
                looks = False
            if re.match("abscess", written, re.I) and (drained or _DRAINED.search(clause)):
                looks = False
            if (looks or written.lower() in _CAPITALS and (start, end) not in known) and not (stated(start, end) or unsure) or written.lower() in _CAPITALS and not written.isupper():
                if written.isupper() and written.lower() in _CAPITALS and not doubt and _AFTER_ALONE.match(clause, end) and re.search(r"(?:^|[,，:：→>])\s*$", clause[:start]) and not _DOSE.search(clause[:start]):
                    if not (first and entry.skin and not clause[:start].strip()):       # 「EN, both shins」一開頭就寫的是診斷；寫在中間的列出來問
                        doubt = DOUBTFUL
                    looks = numbered = True
                lead = not doubt and written.lower() in _LEADS and (first or re.match("abscess", written, re.I)) and (_AFTER_ALONE.match(clause, end) or _TREATED.match(clause, end) or first and (after := _NEXT_WORD.match(clause, end)) and places.mentioned(after[1]))
                another = not doubt and first and written.lower() in _LEADS and bool(_ANOTHER.search(clause[:start]))        # 「另有一顆 nevus」
                if not doubt and first and n and written.lower() in _LEADS and terms[n - 1][2].skin and _WITH_IT.fullmatch(clause[terms[n - 1][1]:start]) and _BEFORE_ALONE.fullmatch(clause[:terms[0][0]]) and _AFTER_ALONE.match(clause, end):
                    another = True
                if another or lead and _BEFORE_ALONE.fullmatch(clause[:start]) and first:
                    pass
                elif written.isupper() and written.lower() in _CAPITALS and looks and numbered:
                    pass
                elif lead or not (numbered or lead or past and not looks) or doubt or written.lower() in _CAPITALS and not written.isupper():
                    continue
                else:
                    doubt = DOUBTFUL                            # 「1. callus」：可能是問題清單，也可能只是描述
            if (" " in entry.code or written in context.OTHERWISE or written.lower() in context.OTHERWISE) and (only := settled.get(written, settled.get(written.lower()))) is not None:        # 病歷別處已經說明是哪一種
                if not only:                                        # 說的不是病：「PRP #3」「tetanus shot」
                    continue
                entry = self._settled[only]
            if " " in entry.code:                                   # 一個說法有好幾種可能：全部列出來給醫師選
                for code in entry.code.split():
                    yield Finding(code, self._names[code], written, specialty.SKIN in specialty.of(code), unsure, doubt=doubt.replace(PAST, DOUBTFUL) or DOUBTFUL, quote=_quote(clause, start, end), past=over)
                continue
            if written.lower() == "pso" and written not in ("PsO", "Pso"):       # 只有這種大小寫確定是乾癬
                if written != "PSO" or not _BEFORE_ALONE.fullmatch(clause[:start]):
                    continue
                doubt = doubt or DOUBTFUL
            place = entry.code[1:] if entry.code.startswith("@") else "k" if entry.code == "L03.019" else ""      # 甲溝炎沒寫哪一指就算手指
            if re.match(r"\s*,?\s*in[- ]situ\b|\s*原位", clause[end:], re.I) and (place or entry.code[0] == "C"):       # 「melanoma in situ」不是侵襲性的
                place = {"d": "e", "b": "f"}.get(place, "")
                if not place:
                    continue
            quote = _quote(clause, start, end) if doubt else ""
            if entry.code == "D17.9" and places.mentioned(clause):     # 「multiple lipomas, both arms」有寫部位
                place = "j"
            if place == "o" and not doubt and len(each := places.pressure_ulcers(self._members["o"], clause[end:])) > 1:
                for one, part in each:
                    narrower, name = self._narrow(one, part)
                    yield Finding(narrower or one, name or self._names[one], written, True, unsure)
                continue
            if place == "b" and (organ := places.inner_organ(clause, start, end)):        # 「SCC, lung」不是皮膚癌
                yield Finding(organ, self._names[organ], written, False, unsure, doubt=doubt.replace(PAST, DOUBTFUL), quote=quote)
                continue
            where = self._beside(clause, terms, n)
            code = places.paronychia(where) if place == "k" and entry.code[0] != "@" else places.chosen(place, self._members[place], where) if place else entry.code
            also_there: list[str] = []
            if not doubt and (place and place in "abcdefghijlmnABCD" or code[:5] == "L03.0"):
                spots = [places.paronychia(part) if code[:5] == "L03.0" else places.chosen(place, self._members[place], part) for part in self._listed_places(clause, end, terms[n + 1][0] if n + 1 < len(terms) else len(clause))]
                spots = list(dict.fromkeys(spots))                 # 「BCC, nose and back」：一顆一顆分開的，每一處都要
                if len(spots) > 1 and not any(self._vague(one) and one[:3] != "L03" or one[:5] == "L03.0" and one[-1] == "9" for one in spots) and not any(one in self._no_site and one[:5] == spots[0][:5] for one in spots[1:]):
                    code, *also_there = spots
            if not place and not doubt:
                for also in places.other_sites(code, where):
                    yield Finding(also, self._names[also], written, entry.skin, unsure)
            if not place:
                code = places.by_cause(places.by_site(code, where), clause[end:], clause[:start])
            if place == "c" and not _ANY_SKIN_CANCER.search(written):
                code, *also_there = (places.specified(one, bool(re.search("sebaceous|皮脂腺", written, re.I))) for one in (code, *also_there))
            if written == "痤瘡" and clause[max(start - 1, 0):start] not in tuple("性型"):       # 只寫痤瘡：沒說是尋常性的
                code = "L70.9"
            if code == "L90.0" and genital:
                code = "N90.4"
            code = places.eyelid(places.genital(places.disc(places.cellulitis(code, where), where), where), where)
            if code[:3] in ("E10", "E11") and (kind_said := _diabetes_type(clause, start, end)) and f"E1{int(kind_said) - 1}{code[3:]}" in self._names:
                code = f"E1{int(kind_said) - 1}{code[3:]}"      # 「DM type 2, insulin dependent」是打胰島素的第二型
            if code[:3] == "N18" and (treated := _DIALYSIS.match(clause, end)) and not _NOT_YET.search(treated[0]):
                code = "N18.6"
            if not place and (kind := _KIND_AFTER.match(clause, end)) and (more := self._bags.get(words.bag(f"{written} {kind[1]}"))) and more.code[:3] == code[:3]:
                code = more.code                                # 「radiation dermatitis, acute」
            if code[:3] in ("I10", "E11", "E10", "N28", "D64", "D50") and _PREGNANT.match(clause[end:]):
                continue                                        # 妊娠的高血壓、糖尿病、貧血是另外的代碼
            if not doubt and not unsure and (kinds := _B_OR_C.get(code)) and not (
                    _LASTING.search(written) or _LASTS_BEFORE.search(clause[:start]) or (lasts := _LASTS_AFTER.match(clause, end)) and not re.match(r"\s*(?![,，;；)）]|$|on\b|s/p|under|with|\d)\w", clause[lasts.end():])):       # 「B肝」沒寫慢性：列出來，不先勾（使用者定案 2026-12-26）
                for kind in kinds:
                    yield Finding(kind, self._names[kind], written, False, False, doubt=DOUBTFUL, quote=_quote(clause, start, end))
                continue
            if code:
                if not doubt and (code[0] not in "@C" and _CHANGES.search(clause[:start]) and not (entry.code[:3] in _ALSO_INFECTED and _WITH_SECONDARY.search(clause[:start])) or places.by_cause(entry.code, clause[end:], clause[:start]) == entry.code and self._another(clause, terms, n, code)):
                    doubt = DOUBTFUL
                if _STROKE.match(code) and (doubt == PAST or not doubt and (_AFTER_IT.search(clause[:start]) or "bedridden" in clause.lower())):
                    if _PALSY.match(clause, end) or doubt == PAST and _WHICH_YEAR.search(clause[:start] + clause[end:]):      # 「CVA with R hemiplegia 2 yrs ago」「2021 stroke」不是現在中風
                        yield Finding("Z86.73", self._names["Z86.73"], written, False, unsure)
                        continue
                    doubt = PAST
                if doubt == PAST:                               # 「lung cancer s/p op 2015」：以前得過的代碼也列，讓醫師選
                    doubt = DOUBTFUL
                    if before := next((past for now, past in _PAST.items() if code.startswith(now)), ""):
                        yield Finding(before, self._names[before], written, entry.skin, unsure, doubt=doubt, quote=_quote(clause, start, end))
                narrower, name = self._narrow(code, self._around(clause, terms, n).replace("乳房外", ""))
                quote = _quote(clause, start, end) if doubt or code[:3] == "G81" else ""         # 偏癱：`_together` 要看是哪一側
                yield Finding(narrower or code, name or self._names[code], written, entry.skin, unsure, doubt=doubt, quote=quote, past=over)
                for another_place in also_there:
                    yield Finding(another_place, self._names[another_place], written, entry.skin, unsure, doubt=doubt, quote=quote, past=over)
                if (code.endswith(".621") and re.search("ulcer|潰瘍", written, re.I)          # 「DM foot ulcer, left big toe」：寫了是哪一處，潰瘍的代碼也要
                        and (also := places.chosen("p", self._members["p"], places.with_heel(where) or f"foot {where}")) != "L97.509"):
                    yield Finding(also, self._names[also], written, True, unsure, doubt=doubt, quote=quote)
                at = end
                while code[:3] == "B35" and not doubt and (more_tinea := _AND_TINEA.match(clause, at)):
                    at = more_tinea.end()
                    if (also := _TINEAS[more_tinea[1].lower()]) != code:
                        yield Finding(also, self._names[also], f"tinea {more_tinea[1].lower()}", entry.skin, unsure)

    def _hurt(self, clause: str, one: injuries.Injury, doubt: str, first: bool, assessed: bool, unsure: bool) -> Iterable[Finding]:
        """外傷：寫在診斷欄、或病史一開頭就寫的先勾；夾在敘述裡的列出來問。徵候欄只是描述，不算。"""
        if doubt == SKIP or not (assessed or first):
            return
        sure = one.sure and (one.leads or assessed and one.placed)
        if not sure and not (assessed and (one.placed or one.leads)) and (one.weak or not one.leads) or one.weak and not assessed:      # 「避免抓傷」「傷口半年不會好」
            return
        doubt = doubt.replace(TOLD, DOUBTFUL).replace(PAST, DOUBTFUL) or ("" if sure else DOUBTFUL)
        for code in one.codes:
            yield Finding(code, self._names[code], clause[one.start:one.end], True, unsure, doubt=doubt, quote=_quote(clause, one.start, one.end) if doubt else "")

    def name(self, text: str, ticked: Sequence[str] = specialty.DEFAULT) -> list[str]:
        """打字搜尋用：這段字就是一個（或幾個）病名時是哪些代碼；只認得其中一小段、看不出來的回空的。"""
        found = list(self._clause(f"A: {text}", ticked, True))
        if not found or any(one.doubt or one.unsure for one in found):
            return []
        left = text.lower()
        for one in found:
            left = left.replace(one.text.lower(), " ")
        left = " ".join(part for part in re.findall(r"[a-z]{2,}|[一-鿿]+", left) if not sites.from_english(part) and not sites.from_word(part)[0] and part not in _PLAIN)
        return [one.code for one in self._together(found, ())] if len(left) * 2 < len(text) else []

    def read(self, history: str, signs: str = "", plan: str = "", have: Iterable[str] = (), today: date | None = None) -> list[Finding]:
        """可以新增哪些診斷，最該帶入的在前面。`have`：病人已經有的 ICD-10。"""
        return self.sort_out(history, signs, plan, have, today).found

    def sort_out(self, history: str, signs: str = "", plan: str = "", have: Iterable[str] = (), today: date | None = None,
                 ticked: Sequence[str] = specialty.DEFAULT) -> Reading:
        """讀病歷，分成確定有的、不確定的、寫沒有的。`ticked`：縮寫認哪幾科。"""
        today = today or date.today()
        have = [_dotted(code) for code in have]
        aside: list[tuple[date, Finding]] = []
        others: list[Finding] = []
        always: list[Finding] = []
        dated: list[tuple[date, Finding]] = []
        fields = [(field, _LONG_RUN.sub(r"\1\1\1", _SPACES.sub("  ", unicodedata.normalize("NFKC", text.replace("\r\n", "\n").replace("\r", "\n")))))
                  for field, text in ((HISTORY, history), (SIGNS, signs), (PLAN, plan))]
        fields = [(field, phrases.plain_items(_tidied(text))) for field, text in fields]
        undated = date.min if any(dates(text, today) for _field, text in fields) else today    # 完全沒有日期，就是這次寫的
        problem = 0
        decided = date.min                      # 處置欄、「A:」後面有確定的診斷：最近是哪一天寫的
        early: set[tuple[str, str]] = set()     # 現在病史、徵候裡寫的
        refuted: set[str] = set()               # 處置欄裡寫「不是」的
        beside: list[tuple[date, Finding]] = []             # 只在「P:」裡提到的、徵候欄裡描述外觀的：有真正的診斷時不先勾
        firm: set[tuple[date, str]] = set()                 # 哪一天、哪個代碼寫成確定的診斷，不是上面那種
        chosen: set[str] = set()                            # 寫在診斷欄的
        chosen_on: dict[str, date] = {}                     # 最近是哪一天寫在診斷欄的；全身性紅斑狼瘡這類，寫在有日期的病史裡也算
        cared: list[tuple[date, str]] = []                  # 處置寫「HTN control」「DM med」的：病史寫了那個病才用得到；沒寫第幾型的是空的
        written_on: dict[str, date] = {}                    # 每個確定的診斷最近寫在哪一天
        own_place: set[str] = set()                         # 診斷欄的濕疹自己寫了部位
        examined: list[tuple[date, Finding]] = []           # 徵候欄（和「O:」後面）寫的
        reports: list[date] = []                # 哪幾天有病理報告的確定診斷
        vulva = bool(_VULVA.search(" ".join(text for _field, text in fields)))        # 「lichen sclerosus」寫在診斷欄，部位寫在徵候欄
        lesions: list[tuple[date, str]] = []                # 切片、切除的是哪一顆
        proofs: dict[date, set[str]] = {}                   # 哪一天的報告是哪一類腫瘤
        seen: dict[date, dict[str, list[str]]] = {}         # 哪一天的徵候、病史寫了什麼：診斷沒寫部位時看這裡
        itching: list[tuple[date, Finding]] = []            # 只寫「pruritus」的
        thought: set[tuple[date, str]] = set()              # 哪一天寫「clinically」什麼病
        reported: set[tuple[date, str]] = set()             # 哪一天的報告寫了哪個代碼
        stages: list[tuple[date, str]] = []                 # 哪一天寫了壓瘡第幾期（整句）
        opened = bool(_DRAINED.search(fields[2][1])) and not dates(fields[2][1], today)      # 處置欄寫了切開引流：這一次的膿瘍是診斷
        settled = context.meanings("\n".join(text for _field, text in fields))
        began: dict[str, date] = {}             # 每個代碼第一次寫在哪一天
        news: list[tuple[date, str]] = []       # 沒有皮膚科確定診斷的那幾天，寫了哪些新的病
        since = three_months_before(today)
        visits = max((day for _field, text in fields for _start, _end, day in dates(text, today)), default=None)
        for field, text in fields:
            # 徵候、處置欄整欄都沒寫日期、病史有寫：這兩欄是這一次看診寫的
            this_visit = (visits if visits >= since else today) if visits and field != HISTORY and not dates(text, today) else None
            for day, entry in ((day or this_visit, entry) for day, entry in entries(text, today)):
                entry = phrases.plain_items(entry)              # 「(2026/12/20) (1) r/o scabies (2) eczema」：拿掉日期才看得出是編號
                drained = bool(_DRAINED.search(entry)) or opened and (day is None or day == visits)
                same = False                    # 上一個皮膚科診斷是不是同一個問題
                listed = False                  # 「A: 1. … 2. …」：後面幾項也是診斷
                exam = field == SIGNS           # 徵候欄，或「O:」之後
                planned = False                 # 在「P:」之後：提到的病多半前面已經寫過
                asking = False                  # 「R/O: 1. … 2. …」：後面幾項都是懷疑的
                for clause in filter(str.strip, CLAUSE.split(entry)):
                    item = phrases.NUMBERED.match(clause)
                    asking = asking if item else phrases.only_asks(clause)         # 「1. scabies suspected」只說那一項，管不到 2.
                    if asking and item:
                        clause = f"r/o {clause[item.end():]}"
                    numbered = bool(phrases.NUMBERED.match(clause))
                    listed = bool(phrases.LABEL.match(clause)) or listed and numbered
                    proved = bool(phrases.PATHOLOGY.match(clause))
                    planned = bool(_PLAN.match(clause)) or planned and not _SECTION.match(clause)
                    exam = bool(_OBJECTIVE.match(clause)) or exam and not _SECTION.match(clause) and not _PLAN.match(clause)
                    same = same and bool(phrases.GOES_ON.match(clause))
                    if not exam and context.names_a_lesion(clause):
                        lesions.append((day or undated, clause))
                    if field != PLAN or exam:
                        seen.setdefault(day or undated, {}).setdefault(SIGNS if exam else HISTORY, []).append(clause)
                    if (itch := _ITCHING.search(clause)) and not phrases.DENIES.search(clause[:itch.start()]):
                        itching += [(day or undated, one) for one in self._clause(f"A: {clause[itch.start():]}", ticked, True) if one.code[:3] == "L29" and not one.doubt]
                    if context.ulcer_stage(clause):
                        stages.append((day or undated, clause))
                    said = list(self._clause(clause, ticked, listed and numbered and not planned, today.year, field == PLAN and not planned, field == HISTORY, gone := [], vulva, settled, drained))
                    news += [(day, "") for _one in gone if day]           # 這一次寫的是「已經好了」：更早那幾次的不再先勾
                    if (planned or field == PLAN) and _CARE.search(clause):       # 「r/o HTN, BP control」「no HTN med」不算：換成單純的病名再讀一次
                        plain = _CARE.sub(lambda care: f"for {care[1] or care[2]}", clause)
                        cared += [(day or undated, _which_diabetes(one, plain) if one.code[0] == "E" else "I1")
                                  for one in self._clause(plain, ticked, False, today.year, field == PLAN and not planned) if _CARED.match(one.code) and not one.doubt and not one.unsure]
                        if planned:                                 # 「P: DM f/u」只是在照顧這個病，不是另一個診斷
                            outside = _CARE.sub("", clause).lower()
                            said = [one for one in said if one.doubt == DENIED or not _CARED.match(one.code) or one.text.lower() in outside]
                    told = field != PLAN and not listed and not numbered
                    described = told and all(one.doubt or _SIGNS.match(one.code) for one in said)
                    for one in said:
                        if this_visit:
                            one = one._replace(when="最近一次　沒有寫日期")
                        if planned or described and _SIGNS.match(one.code) or told and (_COMPLAINTS.match(one.code) or len(said) > 1 and one.code in _BESIDE or one.text in _ONLY_SAID or one.code[:3] != "Z94" and _trigger(clause, one.text)):
                            beside.append((day or undated, one))
                        elif exam and not one.doubt and not one.unsure and not numbered:
                            examined.append((day or undated, one))
                        elif not one.doubt and not one.unsure:
                            firm.add((day or undated, one.code))
                            if day and _WHOLE_BODY.match(one.code):
                                chosen_on[one.code] = max(day, chosen_on.get(one.code, date.min))
                        if not one.doubt and not one.unsure and not _SIGNS.match(one.code):
                            written_on[one.code] = max(day or undated, written_on.get(one.code, date.min))
                            if planned:                                     # 「P: HTN control」：處置寫到的病，過去病史裡的那一個算這一次的
                                chosen_on[one.code] = max(day or undated, chosen_on.get(one.code, date.min))
                        if not planned and (field == PLAN or listed) and not one.doubt and not one.unsure:
                            chosen.add(one.code)
                            chosen_on[one.code] = max(day or undated, chosen_on.get(one.code, date.min))
                            if one.code == "L30.9" and places.mentioned(clause) and not any(_ECZEMAS.match(each.code) for each in said):
                                own_place.add(one.text)
                            if not _SIGNS.match(one.code):
                                decided = max(decided, day or undated)
                        if _THOUGHT.search(clause[:clause.find(one.text)]):
                            thought.add((day or undated, one.code))
                        if field != PLAN:
                            early.add((one.code, one.text))
                        elif one.doubt == DENIED:
                            refuted.add(one.code)
                        if proved and day and one.code[0] in "CD" and not one.unsure and not one.doubt:
                            proofs.setdefault(day, set()).add(one.code[:3])
                        if proved and one.skin and not one.unsure and not one.doubt:
                            reports.append(day or undated)
                            reported.add((day or undated, one.code))
                        if day and one.doubt != DENIED:
                            began[one.code] = min(day, began.get(one.code, day))
                            if not one.unsure and (_REPLACES.match(one.code) if not one.doubt else one.doubt == DOUBTFUL and one.skin and not _SIGNS.match(one.code) and all(each.skin for each in said if each.text == one.text)):
                                news.append((day, one.code))
                        if one.doubt:
                            aside.append((day or undated, one))
                            continue
                        if one.skin or one.unsure:
                            problem += not (same and one.unsure)
                            one, same = one._replace(problem=problem), True
                        if not one.skin and not one.unsure and not _SHORT.match(one.code) and not _ATTACK.search(one.text):
                            others.append(one)
                        elif one.skin and day is None and field == HISTORY and not one.unsure:
                            always.append(one._replace(when="過去病史"))
                        else:
                            dated.append((day or undated, one))
        refused_on: dict[str, date] = {}                                                        # 先寫 r/o，後來寫沒有：照後來的
        for day, one in aside:
            if one.doubt == DENIED:
                refused_on[one.code] = max(day, refused_on.get(one.code, date.min))
        dated = [(day, one) for day, one in dated if not (one.unsure and refused_on.get(one.code, date.min) > day)]
        if rash := next((one for _day, one in dated if one.unsure and one.text == "DM" and any(each.unsure and _LUPUS.match(each.code) for _on, each in dated)), None):      # 「r/o DM/SLE」
            dated = [(day, one) for day, one in dated if one != rash]
            aside += [(today, rash._replace(code=code, name=self._names[code], doubt=DOUBTFUL, unsure=False, skin=code[0] == "M", quote="r/o DM")) for code in ("M33.90", "E11.9")]
        if _MYOSITIS.search(" ".join(text for _field, text in fields)):                         # 寫到 Gottron papules 的 DM 可能是皮肌炎
            for one in [one for one in others if one.code == "E11.9" and one.text == "DM"]:
                others.remove(one)
                aside += [(today, one._replace(code=code, name=self._names[code], doubt=DOUBTFUL, skin=code[0] == "M", quote="DM")) for code in ("M33.90", "E11.9")]
        thought = {(day, code) for day, code in thought if (day, code) not in reported and any(on == day and other != code for on, other in reported)}
        if thought:                                                                             # 「clinically SK, path = BCC」
            aside += [(day, one._replace(doubt=DOUBTFUL)) for day, one in (*dated, *((undated, one) for one in always)) if (day, one.code) in thought]
            dated = [(day, one) for day, one in dated if (day, one.code) not in thought]
            always = [one for one in always if (undated, one.code) not in thought]
        for on in proofs:
            proofs[on] |= {one.code[:3] for day, one in dated if day == on}
        guessed = {(on, text) for on, text in lesions if (after := min((day for day in proofs if day > on), default=None)) and not any(on < other < after for other, _text in lesions)}
        wrong = [(day, one) for day, one in dated if one.code[0] in "CD" and not one.unsure and any(on == day and one.text in text and one.code[:3] not in proofs[min(d for d in proofs if d > on)] for on, text in guessed)]
        aside += [(day, one._replace(doubt=DOUBTFUL)) for day, one in wrong]                     # 「nevus 切除」，後來報告出來是別的腫瘤
        dated = [each for each in dated if each not in wrong]
        no_longer = {one for one in early if one[0] in refuted}                                  # 病史寫 psoriasis，診斷寫「eczema, not psoriasis」
        aside += [(day, one._replace(doubt=DOUBTFUL)) for day, one in dated if (one.code, one.text) in no_longer]
        dated = [(day, one) for day, one in dated if (one.code, one.text) not in no_longer]
        always, others = ([one for one in group if (one.code, one.text) not in no_longer] for group in (always, others))
        burns = [one.code for _day, one in dated if one.code[:2] == "T2"]
        dated = [(day, one._replace(code=code, name=self._names[code]) if (code := injuries.finer(one.code, burns)) != one.code else one) for day, one in dated]
        dated = self._sited(dated, always)
        dated = [(day, self._where_taken(one, [clause for on, clause in lesions if on <= day]) if (day, one.code) in reported else one) for day, one in dated]
        always = [self._where_taken(one, [clause for _on, clause in lesions]) if (undated, one.code) in reported else one for one in always]
        dated, always = self._staged(dated, always, stages, undated)
        dated, always = self._seen_there(dated, always, seen, undated)
        older = [(day, one) for day, one in dated if ITEM_DAY < day < since and one.skin]
        dated = [(day, one) for day, one in dated if day >= since or day <= ITEM_DAY]
        latest = max((day for day, _one in dated if day != ITEM_DAY), default=None)
        if latest is not None and latest != undated:            # 後來換了診斷，只是代碼不屬於皮膚科、或還要問：更早的皮膚科診斷只列出來
            latest = max((latest, *(day for day, code in news if not code or began[code] == day)))
        dated = [(day, one._replace(when=one.when or "沒有寫日期" if day <= ITEM_DAY or one.when else ("最近一次" if undated == today else f"最近一次　{day:%Y/%m/%d}") if day == latest else f"{day:%Y/%m/%d}") if one.problem else one)
                 for day, one in dated]
        recent = [one for day, one in dated if day == latest]
        if date.min < decided >= (latest or decided):           # 處置欄有確定的診斷：徵候欄裡只是表現的，列出來就好
            beside += [(day, one) for day, one in examined if _ON_EXAM.match(one.code) and (day, one.code) not in firm]
        weak = {(one.code, one.text) for day, one in beside if day == latest and (day, one.code) not in firm}
        weak_ever = {(one.code, one.text) for _day, one in beside} - {(one.code, one.text) for _day, one in beside if any(code == one.code for _on, code in firm)}
        main = [one for one in recent if (one.code, one.text) not in weak]
        minor: list[Finding] = []
        strong = [one for one in always if (one.code, one.text) not in weak_ever and not _SIGNS.match(one.code)]
        if main or date.min < decided >= (latest or decided) or strong or any((one.code, one.text) not in weak_ever and _WHOLE_BODY.match(one.code) for one in others):                                # 「telangiectasia」旁邊寫了 rosacea：列出來就好，不先勾
            minor = [*(one for one in recent if (one.code, one.text) in weak), *(one for one in (*always, *others) if (one.code, one.text) in weak_ever)]
            recent = main
            always, others = ([one for one in group if (one.code, one.text) not in weak_ever] for group in (always, others))
            aside = [(day, one) for day, one in aside if one.doubt != DOUBTFUL or not _SIGNS.match(one.code) or (one.code, one.text) not in weak_ever]
        for day, kind in cared:
            chosen_on |= {one.code: max(day, chosen_on.get(one.code, date.min)) for one in others if _CARED.match(one.code) and (one.code.startswith(kind) if kind else one.code[0] == "E")}
        this_visit_day = max((latest or date.min, *chosen_on.values()))
        this_time = {code for code, day in chosen_on.items() if day == this_visit_day}                                   # 這一次的診斷、處置寫到的
        rank = {one.code: (one.code in this_time, written_on.get(one.code, date.min)) for one in others}
        replaced = [one for one in others if one.code[:3] != "B18" and not self._vague(one.code) and any(                # 「PH: CKD stage 3」＋這一次「CKD stage 4」：照這一次的；都是病史就照日期近的
            two.code[:3] == one.code[:3] and not self._vague(two.code) and rank[two.code] > rank[one.code] for two in others)]
        others = [one for one in others if one not in replaced]
        minor += [one for one in replaced if one.code[:3] != "N18"]                                                      # 腎病以前的期別不必列
        sure, unsure = ([one for one in recent if one.unsure is kind] for kind in (False, True))
        if latest is not None and any(day >= latest for day in reports):                        # 病理報告出來了：r/o 不先勾
            unsure = []
        named = {code[:3]: code for code in chosen if not self._vague(code)}                    # 同一類兩個都很明確：診斷欄寫的優先（徵候欄的 dermographism 讓給 CSU）
        sure.sort(key=lambda one: named.get(one.code[:3], one.code) != one.code and one.code not in chosen)
        rough = {one.code for one in unsure if _SOME_CANCER.match(one.code) or any(one.code != other.code and one.text.lower() in other.text.lower() for other in unsure)}
        if unsure and unsure[0].code in rough:                                              # 「疑似皮膚癌」又寫「r/o BCC, nose」：先勾寫得明確的；「tinea」和「tinea corporis」也是
            unsure = sorted(unsure, key=lambda one: one.code[:3] != unsure[0].code[:3] or one.code in rough)
        apart = [*sure, *unsure[:1], *always, *others]
        parts = {one.code for one in (*sure, *always, *others) if (one.code not in chosen or _ONLY_LOOK.match(one.code)) and not _CHRONICUS.search(one.text) and not re.search("痘疤|acne scar", one.text, re.I) and context.is_part(one.code, [each.code for each in (*sure, *always, *others)])}
        if parts:                                                                               # 同一份病歷裡另一個病的表現：列出來就好
            minor += [one for one in apart if one.code in parts]
            apart = [one for one in apart if one.code not in parts]
        joined = self._together(apart, have)
        merged = {one.code for one in apart} - {one.code for one in joined}                     # 已經改用合併碼的，不再單獨列一次
        found = self._distinct([one for one in joined if not one.spare], have)
        written = {(one.code, one.text) for one in sure if one.skin and one.code in chosen} | {(one.code, one.text) for one in (*sure, *always, *others) if one.code[:3] == "B18"}      # B 肝、C 肝也是兩個病
        for one in joined:                                                                      # 診斷欄清楚寫了兩個不同的病、不同的部位：都勾（使用者定案 2026-12-25）
            if (one.code, one.text) in written and not one.unsure and self._another_one(one, [*have, *(each.code for each in found if not each.unsure)]) and one.code not in {each.code for each in found}:
                found.append(one)
        found += self._spare([(today, one) for one in always], today, found, [*have, *merged])            # 同一類的第二個：列出來，不先勾
        if (rash := next((one for one in sure if one.code == "L30.9" and one.text in own_place), None)) and "L30.9" not in {*have, *(one.code for one in found)}:
            if (others_too := [one.code for one in found if _ECZEMAS.match(one.code) and not one.unsure]) and all(code[:3] in ("L21", "L26", "L28") for code in others_too):
                found.append(rash)                                                              # 「eczema legs; SD face」是兩個病
        for one in joined:                                                                      # 第二種糖尿病併發症也列出來，同一個代碼只列一次
            other = re.match(r"E1[013]\.[2-8]", one.code) and not one.unsure and not any(re.match(r"E1[013]", code) for code in have)
            if (one.spare or other) and one.code not in {*have, *(each.code for each in found)}:
                found.append(one._replace(spare=True))
        found += self._spare([(today, one) for one in others if one.code[:3] in ("E10", "E11")], today, found, [*have, *merged])      # 糖尿病的第二種併發症
        found += self._spare([(today, one) for one in minor if not one.skin or one.code in parts], today, found, [*have, *merged])
        found += self._spare(sorted(dated, key=lambda one: one[0], reverse=True), latest, found, [*have, *merged])
        found += self._spare([(day, one._replace(when=f"{day:%Y/%m/%d}　{TOO_OLD}")) for day, one in sorted(older, key=lambda one: one[0], reverse=True)],
                             None, found, have)[:_MOST_OLD]
        if itching and not any(one.skin or re.search("prurit|癢", one.text, re.I) for one in found):                              # 只寫「pruritus」，沒有別的皮膚科診斷
            day, only = max(itching, key=lambda each: each[0])
            if day == max((day for day, _one in (*itching, *dated, *older)), default=day) or day == undated:
                found.append(only._replace(when="最近一次" if day == undated else f"最近一次　{day:%Y/%m/%d}", spare=any(one.skin and one.doubt == DOUBTFUL and not one.past for _day, one in aside)))
        known = {*have, *(one.code for one in found)}
        rest: dict[bool, list[Finding]] = {}
        if date.min < decided >= (latest or decided):
            aside = [(day, one._replace(doubt=DENIED) if one.past and one.doubt == DOUBTFUL else one) for day, one in aside]
        answered = {(one.text, one.quote) for _day, one in aside if one.doubt == DOUBTFUL and any(
            code == one.code or code[:3] == one.code[:3] and self._vague(one.code) or one.code == "L30.9" and _ECZEMAS.match(code) for code in (each.code for each in found if not each.spare and not each.unsure))}
        for certain in (False, True):                               # 不確定的先放：同一個病一處寫沒有、一處看不出來時算不確定
            some = [(day, one) for day, one in sorted(aside, key=lambda one: (not one[1].skin, one[1].doubt == FAMILY, -one[0].toordinal()))
                    if (one.doubt != DOUBTFUL) is certain and (certain or day >= since or day <= ITEM_DAY or not (one.skin or _SHORT.match(one.code)))]
            rest[certain] = []
            for day, one in some:
                vague = self._vague(one.code) and any(code[:3] == one.code[:3] and not (self._vague(code) and len(code) < len(one.code)) for code in known)      # 已經有寫得更明確的
                if one.code in injuries.NOWHERE and (there := injuries.same_place(seen.get(day, {}).get(SIGNS, ()), one.text)):
                    one = one._replace(code=there, name=self._names[there])
                if (one.text, one.quote) in answered and one.doubt == DOUBTFUL or injuries.repeats(one.code, known):
                    continue                                            # 有好幾種意思的，已經知道是哪一種
                if one.code not in known and not (vague and not certain):
                    rest[certain].append(one)
                    known.add(one.code)
        order: dict[tuple[str, str], int] = {}
        for one in rest[False]:
            order.setdefault((one.text, one.quote), len(order))
        doubtful = sorted(rest[False], key=lambda one: order[one.text, one.quote])       # 同一個縮寫的幾種意思排在一起
        only_history = not (sure or always or unsure or any(one.skin for one in doubtful) or any(one.skin and not one.spare for one in found) or any(one.code in this_time for one in others))
        apart_today = set() if only_history else self._only_history(others, this_time, [*sure, *always], have)
        found = [one._replace(spare=True) if one.unsure or not one.skin and one.code in apart_today else one for one in found]
        for kind in sorted({one.code[:3] for one in others if one.code in this_time} - {one.code[:3] for one in found if not one.spare} - {code[:3] for code in have}):
            # 這一次寫到的病，同一類的都被列到旁邊：勾這一次寫的；別處寫得更明確就勾那一個（「PH: DM nephropathy」＋「DM」）
            same_kind = [one for one in found if one.code[:3] == kind and not one.unsure and not one.skin]
            if pick := next((one for one in same_kind if one.code in this_time and not self._vague(one.code)), next(iter(same_kind), None)):
                found = [one._replace(spare=False) if one is pick else one for one in found]
        return Reading(found, doubtful[:_MOST_DOUBTFUL], rest[True])

    def _only_history(self, others: Sequence[Finding], chosen: set[str], today: Sequence[Finding], have: Iterable[str]) -> set[str]:
        """這一次的診斷和處置都沒寫到的過去病史：列出來、不先勾（使用者 2026-12-27，依健保署門診編碼指引）。

        和這一次的診斷合成一個代碼的（「PH: DM」＋「foot ulcer」）算有關，照勾；合併碼要一起寫的腎病、心衰竭期別也是。"""
        quiet = [one for one in others if one.code not in chosen]
        alone = {one.code for one in self._together(quiet, ())} | {one.code for one in quiet}
        loud = [*today, *(one for one in others if one.code in chosen)]
        said = {one.code for one in loud} | {one.code for one in self._together(loud, have)}
        joined = {one.code for one in self._together([*loud, *quiet], have)} - alone - said
        with_them = {"N18": r"I1[23]|E1[013]\.22", "I50": r"I1[13]"}                    # 哪些合併碼要一起寫腎病、心衰竭的期別
        alone = {code for code in alone if code[:3] not in with_them or not any(re.match(with_them[code[:3]], one) for one in joined)}
        return alone - said

    def _sited(self, dated: Sequence[tuple[date, Finding]], always: Sequence[Finding]) -> list[tuple[date, Finding]]:
        """「r/o BCC, nose」切片後只寫「BCC」：同一個病別處寫了部位（而且只有一處），就用那個部位的代碼。"""
        better: dict[str, Finding] = {}
        for vague, codes, _key in self._unsited:
            sited = {one.code: one for one in (*always, *(one for _day, one in dated)) if one.code in codes and one.code != vague}
            if len(sited) == 1:
                better[vague] = next(iter(sited.values()))
        return [(day, one._replace(code=better[one.code].code, name=better[one.code].name) if one.code in better else one) for day, one in dated]

    def _seen_there(self, dated: Sequence[tuple[date, Finding]], always: Sequence[Finding], seen: Mapping[date, Mapping[str, Sequence[str]]], undated: date) -> tuple[list[tuple[date, Finding]], list[Finding]]:
        """診斷沒寫部位：這一天只有一個皮膚科診斷，徵候（沒寫就看病史）又只寫了一處，就用那一處的代碼。"""
        skin: dict[date, set[str]] = {}
        for day, one in (*dated, *((undated, one) for one in always)):
            if one.skin and not _SIGNS.match(one.code):
                skin.setdefault(day, set()).add(one.code)

        def there(day: date, one: Finding) -> Finding:
            if len(skin.get(day, ())) != 1:
                return one
            for vague, _codes, key in self._unsited:
                if one.code == vague:
                    for field in (SIGNS, HISTORY):
                        clauses = seen.get(day, {}).get(field, ())
                        found = {places.chosen(key, self._members[key], part) for clause in clauses for part in _AND_PLACE.split(clause) if places.mentioned(part)}
                        if any(map(_MANY_PLACES.search, clauses)):
                            return one
                        if found:
                            code = found.pop() if len(found) == 1 else vague
                            return one._replace(code=code, name=self._names[code])
            return one
        return [(day, there(day, one)) for day, one in dated], [there(undated, one) for one in always]

    def _where_taken(self, one: Finding, lesions: Sequence[str]) -> Finding:
        """病理報告只寫病名：切片、切除那一句寫的部位（而且只有一處）就是它的部位。"""
        for vague, codes, key in self._unsited:
            if one.code == vague:
                parts = [part for clause in lesions for part in re.split(r"[,，、;；+]|\band\b|[和與]", clause)]        # 一次切好幾顆：先看寫著同一個病的那一顆
                same = [part for part in parts if any(entry.code == f"@{key}" or entry.code in codes for _s, _e, entry in self._terms(part))]
                sited = {places.chosen(key, self._members[key], part) for part in same} - {vague} or {places.chosen(key, self._members[key], part) for part in parts} - {vague}
                if len(sited) == 1 and (code := sited.pop()):
                    return one._replace(code=code, name=self._names[code])
        return one

    def _staged(self, dated: Sequence[tuple[date, Finding]], always: Sequence[Finding], stages: Sequence[tuple[date, str]], undated: date) -> tuple[list[tuple[date, Finding]], list[Finding]]:
        """壓瘡只有一處、第幾期寫在別的地方（而且只有一種）：用那一期的代碼。寫了別的部位的那一句不算。"""
        def with_stage(day: date, one: Finding) -> Finding:
            if one.code[:3] != "L89" or one.code[-1] != "9" or one.unsure:
                return one
            found = {context.ulcer_stage(clause) for on, clause in stages if on == day and (not places.mentioned(clause) or one.code[:5] in ("L89.9", places.chosen("o", self._members["o"], clause)[:5]))}
            code = one.code[:-1] + found.pop() if len(found) == 1 else ""
            return one._replace(code=code, name=self._names[code]) if code in self._names and one.code != "L89.90" else one
        if len({one.code[:5] for one in (*always, *(one for _day, one in dated)) if one.code[:3] == "L89"} - {"L89.9"}) != 1:
            return list(dated), list(always)
        return [(day, with_stage(day, one)) for day, one in dated], [with_stage(undated, one) for one in always]

    def _spare(self, dated: Sequence[tuple[date, Finding]], latest: date | None, found: Sequence[Finding], have: Iterable[str]) -> list[Finding]:
        """沒有建議、但也寫在病歷裡的，由近到遠。同一類的不同診斷都列；已經有同一類的，就不再列「未明示」的。"""
        known, spare = [*have, *(one.code for one in found)], []
        for day, one in dated:
            vague = (self._vague(one.code) and one.code[0] not in "CD" and any(code[:3] == one.code[:3] for code in known)
                     or one.code == "L30.9" and any(_ECZEMAS.match(code) for code in known)
                     or one.code[:3] == "L29" and any(code[0] == "L" for code in known))
            if one.code not in known and not vague and (day == latest or not _SHORT.match(one.code)):
                spare.append(one._replace(spare=True))
                known.append(one.code)
        return spare

    def _together(self, found: Sequence[Finding], have: Iterable[str]) -> list[Finding]:
        """有慢性腎病時，糖尿病和高血壓要用合併的代碼；高血壓加心衰竭也是（ICD-10-CM 編碼原則：沒寫無關就當成有關）。

        腎病、心衰竭的代碼照樣留著，用來說明第幾期。病人原本已經有的診斷也算在內，但不去改它。
        """
        have = [_dotted(code) for code in have]
        sure = [one for one in found if not one.unsure]
        codes = [*have, *(one.code for one in sure)]
        before = {code[4:] for code in have if re.match(r"E1[013]\.", code)}         # 原本就有糖尿病的代碼：不改它，新的併發症照樣列出來
        if not before and any(re.match(r"E1[013]\.9", one.code) for one in sure) and (why := next((one for one in sure if one.code in _WITH_DIABETES), None)):
            # 糖尿病＋多發性神經病變、周邊血管病變…：官方索引寫成「with」的，也用合併的代碼
            found = [one._replace(code=(new := one.code[:4] + _WITH_DIABETES[why.code]), name=self._names[new], text=f"{one.text}＋{why.text}") if one.code in ("E11.9", "E10.9", "E13.9") and not one.unsure else one
                     for one in found if one is not why]
            sure = [one for one in found if not one.unsure]
            codes = [*have, *(one.code for one in sure)]
        elif before:
            found = [one for one in found if one.unsure or _WITH_DIABETES.get(one.code) not in before]
            sure = [one for one in found if not one.unsure]
        elif any(re.match(r"E1[013]\.[2-8]", one.code) for one in sure):                 # 「DM foot ulcer, neuropathy」：已經有合併碼，不另外寫未明示的神經病變
            kind = next(one.code[:4] for one in sure if re.match(r"E1[013]\.[2-8]", one.code))
            found = [one if one.unsure or one.code not in _WITH_DIABETES or one.code == "L92.1" else one._replace(code=kind + _WITH_DIABETES[one.code], name=self._names[kind + _WITH_DIABETES[one.code]], spare=True)
                     for one in found if one.code != "G62.9" or one.unsure]
            sure = [one for one in found if not one.unsure]
        if any(one.code[:5] in ("L97.4", "L97.5") for one in sure):                  # 糖尿病＋足部潰瘍；潰瘍的代碼照樣留著
            found = [one._replace(code=(new := one.code[:4] + "621"), name=self._names[new]) if one.code in ("E11.9", "E10.9", "E13.9") and not one.unsure else one for one in found]
            sure = [one for one in found if not one.unsure]
            codes = [*have, *(one.code for one in sure)]
        if (vein := next((one for one in sure if one.code[:5] == "I83.9"), None)) and any(one.code == "I87.2" for one in sure):      # 靜脈曲張合併鬱積性皮膚炎有自己的代碼
            new = {"I83.91": "I83.11", "I83.92": "I83.12"}.get(vein.code, "I83.10")
            rash = next(one for one in sure if one.code == "I87.2")
            found = [one._replace(code=new, name=self._names[new], text=f"{one.text}＋{vein.text}") if one is rash else one for one in found if one is not vein]
            sure = [one for one in found if not one.unsure]
            codes = [*have, *(one.code for one in sure)]
        for one_code, other, joined, dropped in _BOTH:
            if one_code in codes and (second := next((one for one in sure if one.code == other), None)):
                found = [one._replace(code=joined, name=self._names[joined], text=f"{one.text}＋{second.text}") if one is second else one for one in found if not (dropped and one.code == one_code)]
                sure = [one for one in found if not one.unsure]
                codes = [*have, *(one.code for one in sure)]
        kidney = max((code for code in codes if code.startswith("N18")), key=lambda code: code.replace("N18.9", ""), default="")      # 寫了 CKD 又寫 ESRD：看比較明確、比較後期的
        heart = next((code for code in codes if code.startswith("I50")), "")
        late = kidney in ("N18.5", "N18.6")
        pressure = {(True, True): "I13.2" if late else "I13.0", (True, False): "I12.0" if late else "I12.9", (False, True): "I11.0"}.get((bool(kidney), bool(heart)), "")
        changes = {"I10": pressure, **({"E11.9": "E11.22", "E10.9": "E10.22", "E13.9": "E13.22", "E09.9": "E09.22"} if kidney else {})}
        if any(re.match(r"I1[0-3]", code) for code in have):
            changes["I10"] = ""
            found = [one for one in found if one.code != "I10"]
        because = {one.code: one.text for one in sure}
        if "Z86.73" in because and (weak := next((one for one in sure if one.code[:3] == "G81"), None)):      # 「old CVA with left hemiparesis」是中風後遺症
            side = "I69.354" if re.search(r"\b(?:left|lt|l)\b|左", weak.text + weak.quote, re.I) else "I69.351" if re.search(r"\b(?:right|rt|r)\b|右", weak.text + weak.quote, re.I) else "I69.359"     # 沒寫慣用手時，左側算非慣用側
            found = [one._replace(code=side, name=self._names[side], text=f"{one.text}＋{weak.text}") if one.code == "Z86.73" else one for one in found if one is not weak]
        together = []
        for one in found:
            new = "" if one.unsure else changes.get(one.code, "")
            if new:
                reason = "＋".join(dict.fromkeys(because.get(code, code) for code in ((kidney, heart) if one.code == "I10" else (kidney,)) if code))
                one = one._replace(code=new, name=self._names[new], text=f"{one.text}＋{reason}")
            together.append(one)
        return together

    def _distinct(self, found: Sequence[Finding], have: Iterable[str]) -> list[Finding]:
        """同一類只留一個，寫得比較明確的優先（CKD 和 ESRD 留 ESRD）。"""
        taken = {code[:3] for code in have}
        kept: dict[str, Finding] = {}
        for one in found:
            family = one.code[:3]
            if family in taken:
                continue
            if family in kept and kept[family].unsure is not one.unsure:             # 「HZ; r/o PHN」：懷疑的不能把確定的換掉
                kept[family] = min(kept[family], one, key=lambda each: each.unsure)
            elif family not in kept or kept[family].code == "L89.90" or (self._vague(kept[family].code) or self._rough(kept[family].code, kept[family].text)) and not self._vague(one.code) and not self._rough(one.code, one.text):
                kept[family] = one
        firm = {family for family, one in kept.items() if not one.unsure}
        if len([one for one in kept.values() if one.skin and not one.unsure]) > 1:
            if "L29" in kept and kept["L29"].code == "L29.9":
                del kept["L29"]                                 # 只是癢，已經有別的皮膚科診斷
        if len([family for family in firm if re.match("L6[3-6]", family)]) > 1 and kept.get("L65") and kept["L65"].code == "L65.9":
            del kept["L65"]                                     # 「hair loss, alopecia totalis」
        if "L50" in kept and any(re.search("urticarial vasculitis|蕁麻疹性血管炎", one.text, re.I) for one in found):
            del kept["L50"]
        if "C85" in kept and kept["C85"].code == "C85.90" and any(re.match("C8[1-4]", family) for family in firm):
            del kept["C85"]                                     # 「lymphoma (DLBCL)」
        if "L30" in kept and kept["L30"].code == "L30.9" and any(map(_ECZEMAS.match, kept if kept["L30"].unsure else firm)):
            del kept["L30"]                                     # 只寫濕疹，另外已經寫明是哪一種
        return list(kept.values())
