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
import time
import unicodedata
from bisect import bisect_right
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date
from functools import lru_cache
from itertools import accumulate
from typing import NamedTuple

from . import aftercare, better, bones, by_book, catalog, clinics, context, defined, emergency, everyday, eyeent, eyeent_names, fractures, fronts, general, germs, injuries, inner, kinds, narrow, phrases, places, same_way, shorthand, sites, specialty, stated, sure, surgical, tumours, visits, whole_note, wordings, words
from . import names as reviewed
from .book import Book, visit
from .closer import Closer
from .dates import ITEM_DAY, dates, entries, three_months_before
from .phrases import CLAUSE, DENIED, DOUBTFUL, FAMILY, LABEL, PAST, SKIP, TOLD
from .quick import forget, once, rule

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
    own: bool = False       # 同一類可以有好幾個（右乳癌和左乳癌、肺轉移和肝轉移）
    finer: kinds.Finer | None = None    # 病名旁邊寫了種類、嚴重度、侵犯的器官：「建議改成…」
    whole: bool = False     # `inner` 從一個病名寫出來的（「T2DM with nephropathy and neuropathy」有兩個代碼）：都要
    better: better.Better | None = None     # 官方名稱裡更貼近病歷寫法的代碼：「建議改成…」，不自己換
    plain: tuple[str, str, better.Better] | None = None     # 已經直接用了寫明的型別：原來的代碼、名稱和那個建議，視窗「改回…」用
    against: str = ""       # 病歷寫了什麼，和這個代碼的名稱相反：列出來、不先勾


class Reading(NamedTuple):
    found: list[Finding]        # 最該帶入的在前面
    doubtful: list[Finding]
    denied: list[Finding]       # 包含家人的（`doubt` 是 FAMILY）


class _Entry(NamedTuple):
    """字典裡的一個詞：直接是代碼，或「@」加上部位診斷的字母。"""
    code: str
    skin: bool


class _Ours(_Entry):
    """`clinics` 的寫法：整個詞人工核對過，不再看旁邊的字會不會讓它變成別的病。"""


class _Said(_Ours):
    """`stated` 的寫法：「s/p polypectomy」「s/p ACLR」是這次來的原因，不是以前的事。"""


_DONE_TO = rule(r"\bs/p\b|status post|\bpost\b|\bafter\b|\bold\b|術後|產後", re.I)

_B_OR_C = {code: kinds for kinds in (("B18.1", "B19.10"), ("B18.2", "B19.20")) for code in kinds}
#: 「慢性」說的要是這個肝炎，不是同一句裡的別的病（「慢性濕疹, B肝」）
_LASTING = rule(r"chronic|carrier|\bCH[BC]\b|慢性|帶原", re.I)
_LASTS_BEFORE = rule(r"(?:chronic|慢性?)\s*(?:(?:active|persistent|inactive|viral|病毒性)\s*)*(?:(?:hepatitis\s*)?[BC]\s*型?\s*(?:肝炎?|virus)?\s*(?:、|,|/|\+|and|&|及|和|與)\s*)?(?:hepatitis\s*|病毒性)?$", re.I)
_LASTS_AFTER = rule(r"\s*(?:肝炎|virus|infection|感染|型)?\s*(?:(?:/|、|,|&|\+|and|及|和)\s*(?:H[BC]V|[BC]型?肝炎?|hepatitis [BC])\s*)?[,，(（:：]?\s*(?:(?:inactive|healthy|asymptomatic|不活動性?)\s*)?(?:chronic|carrier|慢性|帶原)", re.I)
_INJURY = _Entry("S", True)     # 外傷：代碼由 `injuries` 決定
_TUMOUR = _Entry("C", False)    # 內臟腫瘤：代碼由 `tumours` 決定
_INNER = _Entry("#inner", False)          # 型別、併發症寫在前後的內科診斷：代碼由 `inner` 決定
_LISTING, _MARK = rule(r"[,，、/+&]|\band\b"), rule(r"\(\s*\+?\s*\)?|^\s*\d{1,2}[.)]|\b(?:mild|moderate|severe|old|chronic|acute|with)\b", re.I)
_SAYS_NO = rule(r"\b(?:no|denied|denies)\b")
_WHOLE = _Entry("W", False)     # 一整串才是一個代碼的：由 `eyeent.wholes` 決定


# ── 哪些字不認 ──
_NEVER = frozenset("雞胸 小口 巨口 小耳 巨耳 凸耳 小唇 巨唇 長頭 斜頭 巨頭 副腎 副指 副趾 結膜變 心肌變 類澱粉變 變症 摩擦症 交疼痛 別不明 指硬化 傳染病 蒼白 抽菸 抽煙 吸菸 吸煙 all ie pe ed dr gu du pu pd tn at an au pa cp ev rd sch net mac mono frequency urgency falls stent "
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
_UPPER_MANY = _UPPER | {f"{one}s" for one in _UPPER}        # 「2 pads/day」
_NOT_DIAGNOSES = rule(r"O8[0-4]|R(?!23\.[13])|T(?!69\.1|78\.[23])|[SVWXY~]|Z(?!94)|D3[7-9]|D4[0148]|L98\.9")      # L98.9：「skin lesions」只是在描述
#: 官方索引裡只有一個字的條目很多是「abnormal」「skin」這種一般的字；像病名的，或列在這裡的才認
_DISEASE = rule(r"(?:itis|osis|oma|emia|iasis|pathy|rrhea|ism|derma|dermia|plasia|trophy|cele|ectasia|ectasis|penia|plegia|philia|dactyly|"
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
_SKIN = rule(specialty.SKIN_CODES)
#: 感冒、腸胃炎這類短期的病，也只看最近日期
_SHORT = rule(r"A0|A4[019]|B34|J0|J1|J2[01]|T78|K52|N10|N30|N34|N39\.0|N61|N7[0-7]|H00|H10|H60|H66|U07")
#: 病歷只寫病名時，不要選到這些更嚴重或復發的代碼
_WORSE = rule(r"\bin (?:relapse|remission)|with coma|crisis or storm$|with .*crisis|orchitis|complications$")
#: 病歷裡寫這個字時的意思，和診斷碼快查的第一個結果不同
_IN_NOTES = {"dm": "E11.9", "皮膚癌": "C44.90", "skin cancer": "C44.90", "paronychia": "L03.019", "甲溝炎": "L03.019", "甲周炎": "L03.019", "urticaria": "L50.9", "蕁麻疹": "L50.9", "tinea": "B35.9", "wart": "B07.9", "verruca": "B07.9", "疣": "B07.9",
             "uremic pruritus": "L29.8", "herpes simplex": "B00.9", "chickenpox": "B01.9", "varicella": "B01.9", "水痘": "B01.9", "std": "A64", "性病": "A64", "phn": "B02.29", "postherpetic neuralgia": "B02.29",
             "hyperhidrosis": "L74.519", "多汗症": "L74.519", "hair loss": "L65.9", "掉髮": "L65.9", "dka": "E11.10", "vaginitis": "N76.0", "urethritis": "N34.2",
             "陰道炎": "N76.0", "尿道炎": "N34.2", "proteinuria": "R80.9", "hematuria": "R31.9", "ascites": "R18.8", "splenomegaly": "R16.1", "epistaxis": "R04.0", "vertigo": "R42", "蛋白尿": "R80.9", "血尿": "R31.9", "腹水": "R18.8", "脾腫大": "R16.1", "流鼻血": "R04.0", "眩暈": "R42",
             "secondary syphilis": "A51.39", "graves disease": "E05.00", "lung abscess": "J85.2", "肺膿瘍": "J85.2", "mumps": "B26.9"}
_SPECIFIC = rule(r"(?:\b(?:ckd|chronic kidney disease)|慢性腎臟?病(?:變)?)\W{0,3}(?:stage|st\.?|g|第)?\W{0,2}(?:([1-5]|iv|v|i{1,3})\s?([ab])?(?![a-z0-9])|([一二三四五])(?=期))", re.I)
_HEPATITIS = rule(r"(?<![a-z])([BC])\s*(?:型)?肝炎?", re.I)
_CKD = {"1": "N18.1", "i": "N18.1", "2": "N18.2", "ii": "N18.2", "3": "N18.30", "iii": "N18.30", "3a": "N18.31", "3b": "N18.32", "iiia": "N18.31", "iiib": "N18.32", "4": "N18.4",
        "iv": "N18.4", "5": "N18.5", "v": "N18.5"}

# ── 病名前後的字 ──
#: 這些字緊接在病名前面時是另一個病；合起來查不到代碼就不列，寧可漏掉也不要給錯的
_CHANGES = rule(r"(?:\b(?:gestational|neonatal|newborn|congenital|hereditary|familial|patholog(?:ic|ical)|juvenile|infantile|postpartum|puerperal|traumatic|tuberculous|malignant|"
                      r"secondary|autoimmune|pseudo|non|(?:drug|steroid|radiation|alcohol|chemo(?:therapy)?|exercise)[- ]?(?:induced|related|associated)?)|"
                      r"(?:妊娠|先天|新生兒|遺傳|家族|病理|繼發|續發|外傷|幼年|嬰兒|惡性|藥物|類固醇)(?:性|型|引起的?|誘發的?)?|接觸(?:到|過)?|\b(?:exposure to|exposed to|contact with))[\s\-]*$", re.I)
#: 「scabies with secondary eczema」「; secondary skin infection」說的是現在一起有的
_ALSO_INFECTED = frozenset(("L01", "L02", "L03", "L08", "L30"))
_WITH_SECONDARY = rule(r"(?:\b(?:with|c|w/|and)|[+&,，]|^)\s*secondary\s+$", re.I)
_PREGNANT = rule(r"\s*-?\s*(?:(?:with|in|during|of|related to)\s+)?pregnan|\s*(?:合併|併)?(?:懷孕|妊娠)", re.I)
#: 一般的英文字，不是拼錯的病名（chance fracture 不是 chancre）
_ORDINARY = frozenset("cnidosis month sclaes sclae sclaly scaley chance change changes scale scales scabs crust papers plague event wants warms prior acute lichens perio motilium stelara traceton vesicare normacol atropine splint spurling fiberoptic achromat agyria nephralgia".split())
#: 這些字不會讓一般的病名變成別的病
_PLAIN = frozenset("acute chronic mild moderate severe recurrent persistent primary diffuse generalized localized disease disorder syndrome with without right left bilateral unspecified "
                   "type specified other infection infective infectious simple common adult senile history".split())
_WORD = rule(r"[a-z0-9]+")
_LATIN_WORD = rule(r"^[a-z]+(?:is|us|um|ta|osa|ica|ba|sea|lex|oma|ema|lor|ans|ens)$|^(?:zoster|plantar)$")      # 病名後半的拉丁字（pedis、cruris、areata）；一般英文字不拿來猜
_PEOPLE = rule(r"([A-Z][a-z]+(?:-[A-Z][a-z]+)+)(?:'s)? (?:syndrome|disease)")
_ABBREVIATION = rule(r"(?<![A-Za-z0-9])(?!\d)(?:[a-z]{1,2}(?=[A-Z]{2}))?[A-Z0-9][A-Za-z0-9]*(?:-[A-Z0-9]+)?(?![A-Za-z0-9])")
#: 病名旁邊的一般用字；其他出現在官方病名裡的字緊貼著時，可能是更長的另一個病
_ORDINARY_NEAR = _PLAIN | frozenset(("incidental", "pediatric", "paediatric")) | frozenset(
    "rul rml rll lul lll lingula lingular bibasilar bibasal hilar first second third with for over has had have under after due without chronic old was were not suspect flare before recurrent post generalized right out known than lesion suspected versus resolved previous from stage grade "
    "secondary more contact stable exclude can deny probable clinically query patient left all multiple superficial cause caused cryotherapy carrier include itching itchy paint risk new may exposure day intact "
    "subacute use complicated complicating involvement involving classified elsewhere early late small large body skin cutaneous form condition pain painful bleeding wound following associated related by "
    "treatment therapy during symptom change abnormal normal episode total subtotal extensive widespread active inactive inflamed infected inflammatory complete partial moderate low high short middle single unilateral long "
    "improved attempt aware topical possible prior tinged track nsaid egfr amoxicillin ketamine testosterone ana hbsag cabg acpa lap palliative hospice saturday splint macroscopic emergent decompression svr scabetic exacerbation poorly uncontrolled controlled well follow followup f u fu onset childhood male female adult elderly age year month week operation surgery laser incision excision steroid topical oral injection phototherapy biopsy trauma scratch stress food drug induced aggravated type status "
    "differentiated moderately minimal slight faint trace marked obvious noticeable one two three four five six ten bil rt lt only class residual remaining left total here there today now new old few several many another other same since x also still just very quite treated improving worse worsening progressive persistent refractory intractable unspecified history past underlying possible likely typical atypical classic main major minor site area region upper lower both side "
    "sacral sacrum coccyx heel ischial ischium trochanter trochanteric trunk extremity limb external internal and the but also still now again since until near around between scalp face facial nose ear neck hand foot body fold crease flexural patch plaque papule nodule vesicle pustule "
    "work benign pathology patho path biopsy report pre biologic evaluation invasive confirmed scaly dry wet oozing crusted erythematous red brown black white pigmented hyperpigmented eczematous family clinical diagnosis diagnosed syndrome disorder disease mite test positive negative group level case".split())
#: 只寫在病名後面、不會變成別的病的字：病情、時間、用藥、檢查
_ORDINARY_AFTER = _ORDINARY_NEAR | frozenset(
    "infarct infarction superimposed hurley diet lifestyle relapse relapsed relapsing back partially slightly fully response respond responding resistant controlled uncontrolled well poorly off continue continued increase increased decrease decreased reduce reduced plan follow followed "
    "return returned recent recently often slowly rapidly spread spreading extend extending persist persisting remain remained similar minimal daily weekly monthly nightly pls please see seen note noted discharge discharged consult consulted "
    "consultation opd ward school job summer winter spring autumn weather heat cold sun sweat sweating sleep sleeping itch burning tender tenderness swelling swell warm peel peeling erosion ulcerated ulceration pus drainage removal clear cleared "
    "suture extraction shave shaved shaving paring removed heal healed healing methotrexate acitretin isotretinoin minocycline doxycycline tacrolimus cyclosporine colchicine prednisolone puva light iga ige salt pasi easi scorad dlqi bsa vigro formation self elbows knees legs shin shins wrists ankles arms forearms thighs calves faces hands fingers toes palms soles cheeks ears eyelids buttocks axillae groins lips nails ears heels backs feet trunk extremities extremity limbs baby infant boy girl worker farmer cook teacher student housewife patient elder".split())
#: 皮膚病前面的部位、樣子
_ORDINARY_BEFORE_SKIN = frozenset(
    "less controlled uncontrolled uncomplicated relapsing remitting resistant current currently longstanding classical asymptomatic symptomatic symmetric symmetrical asymmetric patchy big thick seasonal summer occupational pediatric his her plus "
    "impression provisional working plantar palmar palmoplantar dorsal volar extensor distal proximal lateral medial anterior posterior frontal occipital parietal temporal abdominal truncal interdigital periungual perioral periocular postauricular retroauricular "
    "papular vesicular papulovesicular back nape chin cheek temple forehead eyelid lip chest breast trunk abdomen flank axilla groin buttock thigh calf shin leg arm elbow knee wrist ankle toe toenail fingernail finger palm sole web inframammary intergluteal gluteal perianal genital vulvar scrotal penile nasal labial periorbital infraorbital submental cervical thoracic lumbar inguinal axillary".split())
_TURNS_INTO = rule(r"[痣瘤癌疹瘡斑疣炎性狀]|病變|肉芽")
_ORDINARY_ADJECTIVE = rule(r"(?:慢|急|亞急|復發|反覆|頑固|嚴重|廣泛|瀰漫|泛發|全身|全面|局部|輕|中度|中|重|持續|間歇|對稱|單側|雙側|季節|特發|原發|自發|多發|老年|成人|明顯|典型|活動|感染|搔癢|發炎|續發|次發|色素|糜爛|"
                                r"角化|增生|多處|單一|新發|進行|暫時|習慣|頑強|難治|非典型|炎症|典|退化|續發)[性型樣狀]$")
#: 「AML, in remission」「lung cancer, RLL」：逗號後面說的還是同一個病
_QUALIFIER = rule(r",(?=\s*(?:foot,? and mouth|and mouth disease|(?:a|de)scending aorta|pyoderma gangrenosum|and acne syndrome|in (?:CR|remission)|recurrent|congenital|nontraumatic|functional|juvenile|stage|poor(?:ly)? control\w*|(?:RU|RM|RL|LU|LL)L|L5.S1|unspecified)\b)", re.I)
#: 「背部痣」「左手臂的痣」「臉部多顆痣」：前面只寫了部位、幾顆
_SOME = r"(?:(?:多發性?|良性|[一二兩三多數\d]+[顆個處])的?)?"
_PLACE_BEFORE = r"(?:[左右雙兩側手腳足臂腿背胸腹臉頰額眉鼻唇耳頸頭皮肩臀膝踝肘腕指趾掌底部上下大小前後腰]{1,6}的?)?"
_ALONE = rule(r"\s*(?:(?:A|imp(?:ression)?|dx|diagnosis|診斷|評估)\s*[:：]\s*)?(?:\d{1,2}[.)]\s*)?" + _SOME + _PLACE_BEFORE + _SOME
                    + r"([痣疣癬癤癰疤繭])\s*(?:[(（]?(?:s/p|術後)|[(（]" + _PLACE_BEFORE + r"[)）]|[,，]|$)", re.I)      # 平常「痣」一個字太容易誤認
_ONE_CHARACTER = {"痣": "@h", "疣": "B07.9", "癬": "B35.9", "癤": "@m", "癰": "@n", "疤": "L90.5", "繭": "L84"}
_COLOURS = frozenset("紅黑褐棕白紫黃灰藍粉")
_CHRONICUS = rule(r"\bLSC\b|simplex|神經性|\beczema$|濕疹$", re.I)              # 寫的是診斷，不是在描述樣子
_SOME_CANCER = rule(r"C44\.\d0")                               # 沒說是哪一種皮膚癌的代碼
_ANY_SKIN_CANCER = rule(r"\bskin\b|皮膚癌|皮膚(?:之)?惡性", re.I)       # 只說是皮膚癌，沒說是哪一種
_WEBBED = rule(r"webbed|syndactyl|[併蹼]", re.I)
_ECZEMAS = rule(r"L2[0-68]")                                   # L27 是藥疹，和濕疹沒有關係
_STUCK_RO = rule(r"\b(r/o)(?=[a-z]{4})", re.I)                  # 「r/opsoriasis」
_STUCK_ITEM = rule(r"(?<=[a-z])(?=\d{1,2}\.[A-Za-z]{4})")       # 「1.psoriasis2.tinea」
_THEN_GONE = rule(r"[;；。]\s*(?=(?:(?:now|already|all|has|have|is|was|been|都|現已|目前|後來)\s*)*(?:resolved|healed|cured|cleared|subsided|痊癒|已痊癒|已好|好了)\s*(?:$|[.;；。\n]))", re.I)      # 「ER for urticaria; now resolved」
_DOTTED = rule(r"(?<![A-Za-z.])(?:[A-Z]\.){2,4}(?=[\s,;)]|$)")       # 「V.V. over soles」
_MYOSITIS = rule(r"gottron|heliotrope|shawl sign|V[- ]sign|mechanic'?s? hands?|anti-?(?:MDA|TIF|Mi-?2|Jo)|amyopathic|myositis", re.I)
#: 以前得過、現在沒有的：用「個人病史」的代碼
_PAST = {code: past for past, codes in (item.split("=") for item in (
    "Z85.3=C50 Z85.820=C43 Z85.828=C44 Z85.038=C18 Z85.048=C20 Z85.118=C34 Z85.46=C61 Z85.028=C16 Z85.05=C22 Z85.41=C53 Z85.42=C54 Z85.43=C56 Z85.51=C67 Z85.528=C64 Z85.850=C73 Z85.71=C81 "
    "Z85.72=C82,C83,C84,C85 Z85.6=C91,C92,C93,C94,C95 Z85.818=C10,C11,C13 Z85.810=C02 Z85.01=C15 Z85.07=C25 Z85.841=C71 Z85.21=C32 Z85.47=C62 Z86.007=D04 Z86.006=D03 Z85.821=C4A Z86.73=I60,I61,I63 I25.2=I21 Z86.11=A15 "
    "Z86.711=I26 Z86.718=I82 Z87.11=K25,K26,K27 Z87.01=J1 Z86.010=K63.5 "
    "Z87.442=N20 Z87.440=N39.0 Z86.73=G45 Z86.32=O24.4 Z86.74=I46 Z86.61=G0 Z86.14=A49 Z87.310=M80,M48.5 Z87.410=N87 Z86.16=U07 Z86.19=B17,B18,B19,A51,A52,A53 Z98.49=H25,H26").split()) for code in codes.split(",")}
#: 兩個一起寫時官方有合併碼的：（有這個, 和這個, 改成, 前一個要不要拿掉）
_PLAINER = ((r"S06|S02\.[019]", r"S09\.90"), (r"M80\.0", r"M81\.0"), (r"Z96\.6[45]", r"M19\.90$"), (r"J1?09|J10", r"J11"), (r"T84\.0[36]|T84\.5", r"Z96\.6"))
_BOTH = (("K80.20", "K81.0", "K80.00", True), ("K80.20", "K81.1", "K80.10", True), ("K80.20", "K81.9", "K80.10", True), ("D64.9", "E61.1", "D50.9", True),      # 分成兩項寫的
         ("I25.10", "I20.9", "I25.119", True), ("I25.10", "I20.0", "I25.110", True), ("K74.60", "I85.00", "I85.10", False), ("K74.60", "I85.01", "I85.11", False),
         ("K70.30", "I85.00", "I85.10", False), ("K70.30", "I85.01", "I85.11", False), ("U07.1", "J18.9", "J12.82", False), ("G30.9", "F03.90", "F02.80", False), ("E11.9", "M14.60", "E11.610", True))
_ADJECTIVE = rule(r"\band (?:\w+(?:ic|al|ous|ive|ar)|contact|atopic|acute)$")
_ONLY_GRADE = rule(r"(?:\W|grade|stage|type|class|level|phase|degree|\d++[a-c]?|[ivx]++)+", re.I)
_LOOKS_LIKE = rule(r"\b(?:interface|perivascular|spongiotic|psoriasiform|lichenoid|vacuolar|granulomatous|perifollicular|lymphocytic)\s+(?:and\s+\w+\s+)?$", re.I)      # 病理上的樣子
_RULE_OUT = rule(r"\br\s?/\s?o\b", re.I)
_ONLY_CAUSES = frozenset(("primary lesion", "primary lesions", "primary skin lesion", "primary skin lesions", "secondary lesion", "secondary lesions", "secondary skin lesion", "secondary skin lesions", "塵蟎", "mite", "mites", "染髮劑", "長頭", "小肉芽", "sclerotic plaque", "sclerotic plaques", "cayenne pepper spots", "cayenne pepper spot", "keratotic lesion", "keratotic lesions", "破皮", "neutrophilia"))        # 是原因、是在描述外觀，不是診斷
#: 單獨寫多半是在說檢查：列出來問，不先勾
_TESTS = frozenset(("g6pd", "ebv", "cmv", "肉瘤"))
_FINE = rule(r"\s*[:：]?\s*(?:\(?\s*[-−–]|ok\b|normal|level|neg|check|正常|WNL)", re.I)
#: 平常只當成描述的字，寫在病史一行開頭、後面接部位時：真的是在寫診斷
_LEADS = frozenset("abscess milia milium corn corns callus calluses nevus nevi mole moles".split())
_TREATED = rule(r"\s*[:：]?\s*(?:s/p\b|for excision|excis|remov|shav|laser|cryo|LN2|extract|par(?:ed|ing))", re.I)
_VULVA = rule(r"\b(?:vulva\w*|labi(?:a|um|al)|clitor\w*)\b|外陰|陰唇", re.I)
_DOSE = rule(r"\d\s*(?:#|tab|cap|mg|ml|g\b|cc)", re.I)
_ANOTHER = rule(r"(?:\b(?:another|additional)\b|另外?有?|還有)[^,，;；。:：]{0,8}$", re.I)
_DRAINED = rule(r"\bI\s*&\s*D\b|incision (?:and|&) drain|切開|引流|排膿", re.I)
_LIGHT = rule(r"照光|照射|UVB|308|excimer|準分子", re.I)
_COMMA = rule(r"[,，]\s*")
_CONFIRMED = rule(r"\s*(?:is\s+|was\s+)?(?:confirmed|proved|proven|證實|確診)", re.I)
#: 最近一次寫了這些新的病，就算不是皮膚科代碼，更早的皮膚科診斷也不先勾
_REPLACES = rule(r"M3[0-6]|D86|D89|E80|C8[1-6]|A[0-8]|B")
_WITH_DIABETES = {"L92.1": "620", "G62.9": "42", "I73.9": "51", "K31.84": "43", "H26.9": "36", "I96": "52"}
_SIGNS = rule(r"I78\.1|L65\.9|L81\.[0689]|L92\.9|L90\.5|M25\.[45]|M54|M62\.81|M79\.(?!7)|D49\.2|L94\.[34]|K12\.[01]|K13\.[17]|K14|L85\.[13]|H02\.72|H10\.9|H20\.05|L60\.[18]|L75\.0|I95\.9|L98\.8|L91\.8|G51\.0|"
                    r"N48\.5|N76\.6|D69\.2|L53|L21\.0|L44\.9|E88\.1|L29|L73\.1|L68\.9|K05|H11\.23|N50\.89|D72\.10|L60\.2|L81\.3|L97|L98\.49|I83\.90|R(?!73)")
#: 處置欄已經寫了診斷時，只寫在徵候欄的這些多半是那個病的樣子
_ONLY_SEEN = rule(r"I78\.1|L98\.7|L90\.5|L81")
_ON_EXAM = rule(rf"(?:{_SIGNS.pattern})|L73\.8|L90|L30\.9|L28\.0|L02|L60|L70\.0|L73\.9|L08\.9|L84|D36\.1|D23\.9|N64\.0|L95\.0|H1[0-6]|L98\.4|L13\.9")
#: 好了就是好了的病：寫「已經好了」而且這一次有別的診斷時，不必再問
_ACUTE = rule(r"O|T14\.91|B0|B3[5-7]|B8[5-8]|L0|L2[2-57]|L30|L42|L5[01]|L70|L84|K3[5-7]|J")
_WHICH_YEAR = rule(r"(?<!\d)(?:19|20)\d\d(?!\d)|\d+\s*(?:years?|yrs?|y)\s*ago|年前", re.I)
#: 現在病史裡的誘因、伴隨的不舒服：有真正的診斷時也只列出來
_LOOSE = rule(r"F32\.A|J45\.90|M54\.(?:50|9)$|J40$")
_COMPLAINTS = rule(r"J0[0-6]|J34\.89|K06\.8|K08\.89|K12\.1|M25\.5|H57\.1|H92\.[012]|H04\.(?:12|20)|H43\.39|H53\.[128]|H91\.9|H93\.[18]|N92\.6|M79\.(?!7)|M54")
_BESIDE = frozenset(("I78.1", "L92.9", "L98.8"))                      # 和病名寫在同一句的「telangiectasia」「granulation tissue」
_ONLY_SAID = frozenset(("癢疹", "痣", "黑痣", "mole", "moles", "pimple", "pimples", "青春痘", "痘痘", "睡不著", "失眠"))
_AFTER_IT = rule(r"\b(?:after|post|following|since)[\s-]+(?:an?\s+|recent\s+)?(?:[\w-]+\s+(?:use\s+)?for\s+(?:an?\s+)?)?$", re.I)
_THEN = rule(r"\s*(?:之?後|\d+\s*(?:天|週|周|個月)後)")
_WHOLE_BODY = rule(r"M3[0-6]|D86|E80|Q8|D89")                  # 會有皮膚表現的全身性疾病
_PLAN = rule(r"\s*(?:\d{1,2}[.)]\s*)?(?:P|plan|tx|treatment|處置|治療計[畫劃])\s*[:：]", re.I)
_CARED = rule(r"I1[0-6]|E(?:0[89]|1[013])\.")                 # 高血壓、糖尿病的代碼
#: 「HTN control」「DM med」「monitor BP for HTN」：在照顧這個病，但單靠這一句不當成診斷
_CARE = rule(r"(?<!pulmonary )(?<!portal )(?<!ocular )(?<!intracranial )\b(HTN|hypertension|(?:type\s*(?:[12]|I{1,2})\s+)?(?:(?:T[12])?DM|diabetes))\s+(?:diet\s+|sugar\s+|BP\s+)?(?:control|meds?\b(?:\s+refill)?|medicat\w*(?:\s+refill)?|medicine|drugs?\b|pills?\b|f/u)"
                   r"|(?:\b(?:monitor|check|recheck|measure|follow|control)\s+)?\b(?:BP|blood pressure|sugar|HbA1c)\s+(?:for|due to|d/t)\s+(HTN|hypertension|(?:type\s*(?:[12]|I{1,2})\s+)?(?:(?:T[12])?DM|diabetes))\b", re.I)
_OBJECTIVE = rule(r"\s*(?:O|PE|P/E|exam(?:ination)?|理學檢查)\s*[:：]", re.I)
_SECTION = rule(r"\s*(?:\d{1,2}[.)]\s*)?(?:[SOA]|imp(?:ression)?|dx|diagnosis|assessment|診斷|評估)\s*[:：]", re.I)
_DEEP = rule(r"S\d[2-8]")                                   # 骨折、脫臼、神經血管：皮膚科病歷裡多半是過去病史
_PAST_LIST = rule(r"\s*(?:PH|PMHx?|past (?:medical )?(?:history|hx)|underlying(?: disease)?s?|過去病史|病史)\s*[:：]", re.I)
#: 處置欄裡單獨寫的「TV」「abscess, right forearm」就是診斷，不必寫「A:」
_BEFORE_ALONE = rule(r"\s*(?:\d{1,2}[.)]\s*)?(?:(?:excise|excision(?: of)?|remove|shave|cryo(?: for)?)\s+(?:\d{1,2}\s+)?)?(?:(?:cervical|thoracic|lumbar|lumbosacral|knees?|hips?|spontaneous|nontraumatic|hypertensive|both|bil\.?|(?:R|L)['’]?t\.?|[CTL]-?\d{1,2}(?:[-/](?:[CTLS]-?)?\d{1,2})*|multiple|bilateral|left|right|chronic|acute|recurrent|generali[sz]ed|severe|mild|persistent|diffuse|locali[sz]ed|MRSA|MSSA|staph\w*|infected|a|an)\s+)*(?:(?:corn|callus|nevus|scar|wart)s?\s+and\s+)?", re.I)
_ONLY_SUSPECTED = rule(r"\b(?:suspicious|suspected|suspect|susp|r/o|probabl[ey]|possibl[ey]|favou?r(?:ed|ing)?|likely)\b|疑似|懷疑", re.I)
#: 自己一項時算另一個問題的症狀；血尿、腹痛、頻尿多半就是同一份病歷裡那個病的表現
_OWN_SYMPTOM = rule(r"R(?!10\.[^1]|3[0-9]|73)")
#: 「epigastralgia, r/o PU」自成一行：這個症狀就是這一次的診斷
_ASKED = rule(r"\s*(?=[A-Za-z ]{3,30}[,，]?\s*(?:r/?o\b|cause\b)|suicidal ideation\b)", re.I)
_ARROW = rule(r"\s*(?:→|[-=]+>)")
_AFTER_ALONE = rule(r"\s*(?:$|superimposed\b|[,，(（/、+&?？]|[x×*]\s*\d|(?:about\s+)?\d+(?:\.\d+)?\s*(?:[x*×/]\s*\d+(?:\.\d+)?\s*)?[cm]m\b|(?:rather|not)\b|(?:due|secondary) to\b|r/?o\b|only\b|f/?u\b|dx\b|since\b|for \d|(?:over|on|of|at|in)\s|(?:R|L|rt|lt|left|right|bil|bilateral)\b)", re.I)
#: 沒勾皮膚科時，這一科自己的縮寫前後可以有什麼
_POLYP = rule(r"K63\.5|K62\.1|K31\.7|D12|D13\.1")
_REMOVED_NOW = rule(r"[^;；。\n]{0,24}?\bs/p\s+(?:\w+\s+){0,2}?(?:polypectomy|EMR|ESD|CSP|HSP|snar\w+)\b", re.I)
#: 「old lacunar infarct, no residual deficit」：以前中風，沒有留下後遺症
_ASKS_BEHIND = rule(r"\w[^\n]*?(?:\br/o\b|\brule out\b|\bsuspect|疑|懷疑)", re.I)
_NO_TRACE = rule(r"\b(?:no|without|w/o)\s+(?:\w+\s+)?(?:residual|sequela|deficit)|\bfull(?:y)? recover|無(?:明顯)?後遺症", re.I)
_BEFORE_OURS = rule(rf"(?:{LABEL.pattern})?\s*(?:\d{{1,2}}[.)]\s*)?(?:(?:mild|moderate|severe|chronic|early|late|onset|advanced|active|known|acute|recurrent|left|right|bilateral|(?:L|R|Lt|Rt|Bil)\.?)[\s-]+)*", re.I)
_AFTER_OURS = rule(rf"{_AFTER_ALONE.pattern}|\s*(?:with|w/|type|under|treatment\b|tx\b|therapy\b|improv|stable|regular)", re.I)
_TINEAS = {"pedis": "B35.3", "cruris": "B35.6", "corporis": "B35.4", "capitis": "B35.0", "barbae": "B35.0", "unguium": "B35.1", "manuum": "B35.2", "manus": "B35.2", "manum": "B35.2", "faciei": "B35.8"}
_AND_TINEA = rule(rf"\s*(?:,|/|&|\+|\band\b|\bet\b|\bwith\b)+\s*(?:and\s+)?({'|'.join(_TINEAS)})\b", re.I)          # 「tinea corporis et cruris」
_DIALYSIS = rule(r"[^,，;；。]{0,20}?(?:洗腎|透析|\b(?:HD|H/D|CAPD|dialysis|hemodialysis)\b)", re.I)
_NEXT_PLACE = rule(r"\s*(?:[,，、:：&+]|\band\b|[和與及])?\s*((?:(?!and\b)[A-Za-z]+\.?[ ]*){1,4}|[一-鿿]{1,7}?)(?=\s*(?:$|[,，;；。、&+()（）/]|and\b|[和與及]))", re.I)      # 「nevi: left palm, left sole」一處一處地讀
_WITH_IT = rule(r"\s*(?:[,，、+/&]|\band\b|[和及與])+\s*(?:multiple\s+)?", re.I)       # 「wart + corn」
_NEXT_WORD = rule(r"\s*[:：]?\s+([A-Za-z]{3,})")
#: 「breast cancer s/p RT」「RT 25 fx」是放射治療，不是右邊；「s/p RT knee surgery」是右邊
_RADIATION = rule(r"(?:(?<=s/p )|(?<=post )|(?<=after )|(?<=under )|(?<=during )|(?<=received )|(?<=[a-z] and )|(?<=\+ ))RT(?=\s*(?:$|[,，;；.)）\n+]|(?:for|on|in|since|x|\d)\b))|\bRT(?=\s*(?:\d+\s*(?:fx|fr|c?Gy)|planned|done|completed|finished|course|field)\b)", re.I | re.M)
_BOTH_SIDES = rule(r"\b(?:(?:right|rt|r)\s*(?:and|&|\+)\s*(?:left|lt|l)|(?:left|lt|l)\s*(?:and|&|\+)\s*(?:right|rt|r))(?=\s+[a-z])", re.I)       # 「right and left leg ulcer」
_AND_PLACE = rule(r"[,，、;；+&]|\band\b|[和與及]|(?=\b(?:R|L|Rt|Lt|right|left)\b)|(?=[左右])", re.I)
_MANY_PLACES = rule(r"\b(?:limbs|extremities|generali[sz]ed|widespread|whole body|diffuse|disseminated)\b|全身|四肢|多處|到處", re.I)
_ITCHING = rule(r"\bpruritus\b|搔癢症", re.I)
_ONLY_LOOK = rule(r"I78\.1|L90\.5|L81|B34\.9")                             # 寫在診斷欄也只是另一個病的樣子
_SQUAMOUS = rule(r"SCC|squamous|鱗狀", re.I)
_LUPUS = rule(r"M3[2-6]|L93")
_ATTACK = rule(r"\battack\b|發作", re.I)                        # 「gout attack」只算那一次的
#: 名稱裡沒說是哪一處的
_NO_SITE = rule(r"unspecified (?:parts?|sites?|upper|lower|limb|ear|eye|hand|foot|side)|skin, unspecified|^(?:Cutaneous abscess|Cellulitis|Furuncle|Carbuncle), unspecified|unspecified site")
_VOLUME = rule(r"\d+\s*ml", re.I)                               # 「ILI 0.2 ml」不是 mucolipidosis II
#: 排版用的一長串空白、線、點：縮短，不然後面的規則會越找越慢
#: 「scald burn R hand 2nd degree」「燙傷 二度」→ 先寫度數
_BURN_AT = rule(r"\b((?:(?:chemical|acid|alkali(?:ne)?|caustic) )?)(?:scald |thermal )?burns?\s+(?:of |on )?((?!\d|(?:first|second|third)\b)[^,;，；&()\n]{1,25}?)\s*,?\s*((?:1st|2nd|3rd|first|second|third)[- ]degree)\b", re.I)
_BURN_THEN_DEGREE = rule(r"((?:化學性?|強?[酸鹼]性?)?(?:燒燙?|燙|灼)傷)\s*([一二三][度級])")
_SCALD = rule(r"(?<=degree )(?:scald|thermal)\s+(?=burn)", re.I)
#: 病理報告一罐一罐寫：「(A) back: BCC (B) R arm: SK」
_EACH_JAR = rule(r"(?=[(（][B-H][)）]\s*[A-Za-z一-鿿])[(（][B-H][)）]\s*(?=[^()（）\n]{1,30}[:：])")
_SPACES = rule(r"[^\S\n]{3,}")
_LONG_RUN = rule(r"([^\w])\1{3,}")
#: 「clinically SK」：當天病理報告是別的病時，臨床的印象不算
_THOUGHT = rule(r"(?:\b(?:clin(?:ical(?:ly)?|\.)?|pre-?(?:op(?:erative)?|biopsy))(?:\s*\b(?:dx|diagnosis|impression|imp|was|is|suspect\w*|favou?r\w*|looks? like|as|r/o)\b)*\s*[:：=]?\s*(?:an?\s+)?|臨床(?:上)?(?:診斷|懷疑|像|為|是|看)*\s*[:：]?\s*)$", re.I)
_STROKE = rule("I6[0-3]")
_MAN = rule(r"\b(?:male|man)\b|男", re.I)
#: 「DM with CKD stage 4」：拆成兩個病讀，第幾期才不會漏掉；`_together` 會再合成
_DIABETIC_KIDNEY = rule(r"(.*\W(?:dm|diabetes(?: mellitus)?)|dm|t[12]dm|diabet(?:es(?: mellitus)?|ic)|糖尿病)\W*(?:with|and|&|\+|,|合併)?\W*(?:ckd|chronic kidney disease|慢性腎臟?病)", re.I)
_STAGE_NEXT = rule(r"\W*(?:(?:st(?:age|g)?|gr(?:ade)?|G)?\W*[1-5](?!\d|\s*(?:years?|months?|yrs?|/|\.))|第?[一二三四五][期級])", re.I)        # 有寫第幾期才另外帶一個慢性腎臟病的代碼
_PALSY = rule(r"\s*(?:with|w/|\+|,|and|合併|併)?\s*(?:\w+\s+)?(?:sided\s+)?(?:hemiplegia|hemiparesis|偏癱)", re.I)
# 糖尿病是第幾型：寫在病名裡、前面或後面都算，中間只可以隔著這幾個字。後面接著別的東西的型別（type 1 hypersensitivity）不是糖尿病的
_OTHER_TYPES = (r"(?!\W{0,3}(?:hypersens|(?:allergic |drug )?reaction|allerg|collagen|inflamm|immun|interferon|IFN|cytokine|helper|T[- ]?(?:cell|helper)|Th\d|respiratory|resp\b|RF\b|lepra"
                r"|neurofib|NF\b|RTA\b|renal tubular|MI\b|myocard|cryoglob|HRS\b|hepatorenal|autoimmune|error|skin|HSV|herpes|rosacea|psoria|HAE\b|angioedema|CRPS|SMA\b|過敏|反應|膠原|呼吸|發炎|單純|疱疹|皰疹|酒糟|乾癬|血管|痲瘋))")
_BESIDE_DM = r"mellitus|insulin|dependent|diet|sugar|control|med\w*+|refill|f/u|follow[- ]?up"
_WHICH_TYPE = {n: (rule(rf"\bT{n}(?=DM)|{mark}", re.I), rule(rf"(?:[\s()（）,，-]|{_BESIDE_DM})*{mark}{_OTHER_TYPES}", re.I),
                   rule(rf"(?:{mark}|(?:^|[:：]|\d[.)])[\s(（]*{mark}[\s)）]*[,，])(?:[\s()（）-]|{_BESIDE_DM})*$", re.I))
               for n, mark in (("1", r"(?:type\s*(?:1|I)\b|第\s*[一1]\s*型)"), ("2", r"(?:type\s*(?:2|II)\b|第\s*[二2]\s*型)"))}
_NOT_YET = rule(r"未|沒|不|準備|考慮|\b(?:no|not|without|before|pre|plan|consider|refuse[ds]?)\b", re.I)
_KIND_AFTER = rule(r"\s*[,，]\s*(cutaneous|amyopathic|acute|chronic|subacute|irritated|inflamed|infected|bullous|recurrent|disseminated)\b(?!\s+[a-z])", re.I)
#: 逗號後面的形容詞接著別的名詞：說的是下一個病（「alcohol use disorder, severe hypertension」）
_TAIL = rule(r"[,，]\s*(?:mild|moderate|severe|recurrent|chronic|acute)$", re.I)
_NEXT_DISEASE = rule(r"\s+(?!(?:episode|type|form|stage|degree|with|without|w/o|in|on|and|or|for|under|since|over|at|of|to|now|major|single|psychotic|depress\w*|s/p|f/u|treated|status|disease|disorder)\b)[A-Za-z]{2,}", re.I)
_NOTHING: Mapping[str, str] = {}
_LONGEST = 8                        # 一個診斷最多幾個英文字；中文最多幾個字是這個的兩倍


@lru_cache(maxsize=None)
def _entry(code: str) -> _Entry:
    """同一個代碼共用一份，少占記憶體。"""
    return _Entry(code, bool(_SKIN.match(code)))


def _dotted(code: str) -> str:
    """HIS 裡的代碼有時沒有小數點：N186 → N18.6。"""
    return f"{code[:3]}.{code[3:]}" if len(code) > 3 and code[3] != "." else code


def _cuts(text: str, at: int) -> bool:
    """從這裡切開會不會把英文縮寫切成兩半：「AFP追蹤」不是「AF」。"""
    return bool(at) and text[at - 1:at + 1].isascii() and text[at - 1:at + 1].isalpha() and len(text) > at


#: 只有英文字母才猜拼字：「AFP追蹤」整串當成一個字，會被猜成「AF」
_LETTERS = re.compile("[A-Za-z\u00c0-\u024f]+").fullmatch


#: 同一段話：到逗號、句號為止
_PIECE = rule(r"[,，、;；:：.。/()（）\n]")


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
_KIND_BEHIND = rule(rf"\b((?:contact |hand )?(?:eczema|dermatitis)|psoriasis)\s*(?:[,，:：]\s*|[(（]\s*)({_KINDS})(?:[- ]type)?\s*[)）]?(?=\s*(?:$|[,，;；。&+/\n]|and\b))", re.I | re.M)
_LEG_SITE = r"(?:(?:both|bil(?:ateral)?|L|R|Lt|Rt|left|right)\.?\s+)?(?:medial |lateral )?(?:ankles?|malleol(?:us|i|ar)|shins?|calf|calves|lower legs?|pretibial(?: area)?)"
_OTHER_ULCER = r"(?<!pressure )(?<!venous )(?<!stasis )(?<!arterial )(?<!ischemic )(?<!diabetic )(?<!DM )(?<!neuropathic )(?<!chronic )(?<!varicose )(?<!vasculitic )(?<!decubitus )(?<!no )"
_LEG_ULCER = rule(rf"{_OTHER_ULCER}\bulcers?\s*(?:[,，]\s*|(?:over|on|at|of)\s+|\s)(?:the\s+)?({_LEG_SITE})\b", re.I)
_ULCER_OF_LEG = rule(rf"{_OTHER_ULCER}\b({_LEG_SITE})\s+ulcers?\b", re.I)
#: 「venous leg ulcer, left ankle」「pressure L ankle ulcer」：已經說了是哪一種潰瘍，不改寫成慢性潰瘍
_WHICH_ULCER = rule(r"\b(?:pressure|venous|stasis|arterial|isch?a?emic|diabetic|DM|neuropathic|varicose|vasculitic|decubitus|traumatic|malignant|aphthous|genital|oral)\b[^,，;；。:：\n]*$", re.I)


def _chronic_ulcer(m: re.Match[str]) -> str:
    return m[0] if _WHICH_ULCER.search(m.string[max(m.start() - 60, 0):m.start()]) else f"chronic ulcer, {m[1]}"


_FINE_SIDE = rule(r"[左右][手腳腿臂足踝膝腳]{1,2}\s*(?:正常|沒事|無異常|ok\b)", re.I)
_VEIN_PAIN = rule(r"\bvaricose veins?\s*[,，]?\s*(?:(?:of|over|in|on)\s+)?((?:(?:both|bil(?:ateral)?|L|R|Lt|Rt|left|right|[LR]['’]t)\.?\s+)(?:lower )?(?:legs?|limbs?|extremit(?:y|ies)))\s*[,，]?\s*with (?:leg )?pain\b", re.I)
_KIDNEY_AML = rule(r"\bAML(?=\s*(?:[,，]\s*)?(?:(?:over|of|in|at)\s+)?(?:the\s+)?(?:(?:both|bil(?:ateral)?|L|R|Lt|Rt|left|right|[LR]['’]t)\.?\s+)?(?:kidneys?|renal)\b)|\b(?:kidney|renal) AML\b")
_VACCINATION = rule(r"\b(vaccination|immuni[sz]ation)\s*[,，:]\s*(influenza|flu|covid(?:-?19)?|pneumococcal|zoster|HPV|hepatitis [AB]|tdap|MMR|varicella)\b", re.I)
_SURFACE_SSI = rule(r"\b(?:surgical|post-?op(?:erative)?|op) (?:wound|site) infection\s*[,，(（]\s*superficial\b[)）]?|\bsuperficial (?:surgical|post-?op(?:erative)?|op) (?:wound|site) infection\b", re.I)
_SWOLLEN_NODES = rule(r"\b(?:LAP|lymphadenopathy|LNs? enlargement)\s*[,，]?\s*(?:(?:over|at|of|in)\s+)?((?:(?:both|bil(?:ateral)?|L|R|Lt|Rt|left|right|[LR]['’]t)\.?\s+)?(?:neck|cervical|axillae?|axillary|groins?|inguinal|submandibular|supraclavicular)\b)", re.I)
#: 讀之前先把寫法整理成規則認得的樣子，依序做
_TIDY = ((rule(r"\b(gr|st)\.\s*(?=(?:IV|I{1,3}|[1-4])\b)", re.I), r"\1 "), (rule(r"\b((?:pressure|decubitus|bed)\s?(?:ulcer|sore|injury)s?\b[^\n;,]{0,40}?)(?:greater )?trochanter(?:ic)?\b", re.I), r"\1hip"), (rule(r"\b(?:greater )?trochanter(?:ic)?(?=\s+(?:pressure|decubitus|bed)\s?(?:ulcer|sore|injur))", re.I), "hip"),
         (rule(r"\bdeg\.?(?=\s+(?:burn|scald))", re.I), "degree"), (rule(r"\bnon[- ]melanoma", re.I), "nonmelanoma"), (_KIND_BEHIND, r"\2 \1"), (_LEG_ULCER, _chronic_ulcer), (_ULCER_OF_LEG, _chronic_ulcer),
         (_FINE_SIDE, " "), (rule("內踝|外踝"), "腳踝"), (rule("(?<![腳足])踝"), "腳踝"), (rule("黃褐斑塊"), "黃褐色斑塊"), (_RADIATION, "radiotherapy"), (_BOTH_SIDES, "bilateral"), (_EACH_JAR, "; "), (_BURN_AT, r"\3 \1burn \2"), (_SCALD, ""), (_BURN_THEN_DEGREE, r"\2\1"),
         (rule(r"\bdegenerative\s+(?=(?:OA|osteoarthritis)\b)", re.I), ""), (_VEIN_PAIN, r"varicose veins with pain, \1"), (_KIDNEY_AML, "renal AML"), (_VACCINATION, r"\2 \1"), (rule(r"\b(abnormal|elevated) (?:liver function(?: tests?)?|LFTs?)\b", re.I), r"\1 LFT"), (_SURFACE_SSI, "superficial surgical wound infection"), (_SWOLLEN_NODES, r"localized lymphadenopathy, \1"),
         (rule(r"\b(?:alopecia areata|AA)\b\s*[,，(（-]?\s*(totalis|universalis)\b(?:\s+type)?[)）]?", re.I), r"alopecia \1"),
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


#: 皮膚科的縮寫裡，哪一科寫都是同一個病的
_EVERY_FIELD = frozenset("SLE SSc PsA PHN DLE SCLE SJS TEN SjS".split())
_INFECTED = rule("A|B|J|N39|N1[02]|L0[0-8]|H66|K3[57]")


def _once_each(found: Sequence[Finding]) -> list[Finding]:
    """同一個代碼只列一次；已經包含在診斷裡的（感染的發燒、停經後陰道炎的停經）只列出來。"""
    ready = {one.code for one in found if not one.spare and not one.unsure}
    inside = {"R50.9": any(_INFECTED.match(code) for code in ready), "Z78.0": any(code[:3] == "N95" for code in ready)}
    kept: dict[str, Finding] = {}
    for one in found:
        if one.code not in kept or kept[one.code].spare and not one.spare:
            kept[one.code] = one._replace(spare=True) if inside.get(one.code) else one
    return list(kept.values())


#: `Reader.warm_up` 讀的（病史, 徵候, 處置）：編的，不是病人的。各科常見的寫法都有一點，常用的規則才會先編譯好
_MADE_UP = (
    *((line, "", "") for line in ("2026/12/01 itchy rash on both legs for 2 weeks, denied fever", "PH: HTN", "type 2 DM with CKD stage 3", "CHF", "old stroke", "hepatitis B carrier",
                                  "115/12/10 fell from stairs today, right wrist pain and swelling, no LOC; family history: breast cancer (mother)", "12/20 左膝痛、咳嗽三天，無發燒")),
    *(("", line, "") for line in ("erythematous papules and scaly plaques over trunk, bil. lower legs", "L't index finger laceration 2cm, burn 2nd degree on R't forearm", "BCVA OD 0.8, IOP 15; HbA1c 7.2")),
    *(("", "", line) for line in ("1. Atopic dermatitis, r/o psoriasis\n2. Tinea pedis, bilateral", "3. HTN, DM type 2 with nephropathy, hyperlipidemia", "COPD with acute exacerbation; pneumonia",
                                  "5. Right distal radius fracture, s/p ORIF", "6. Lung adenocarcinoma, stage IV with bone metastasis, on osimertinib", "7. Cataract OU, dry eye",
                                  "8. OA knee, left; low back pain, HIVD L4-5", "9. MDD, insomnia; GERD, gastric ulcer", "10. 蕁麻疹、右足底疣、甲溝炎", "P: topical steroid bid, avoid scratching, f/u 2 weeks, watch out for infection")))


class Reader:
    """把整本診斷碼整理成「病歷上會寫的詞 → 代碼」。做好之後就不再需要 `Book`，只占一點記憶體。"""

    def __init__(self, book: Book) -> None:
        self._again = better.Again(book)
        self._sure = sure.Sure(book, self._again)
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
        for name, codes in eyeent_names.many():
            for code in codes.split():
                self._remember(book, code)
            self._add(f"{codes} ", (name,))
        self._reviewed = frozenset(words.clean(name) for name in (*reviewed.many(), *(name for _code, said in reviewed.rows() for name in said)))
        for code, said in reviewed.rows():
            self._remember(book, code)
            self._add("@" + group if (group := book.groups[book.row[code]]) else code, said)
        for codes, said in surgical.NAMES.items():
            for code in codes.split():
                self._remember(book, code)
            self._add(f"{codes} " if " " in codes else codes, said.split("、"))
        self._sides = eyeent.Sides(book)
        for code in (*sorted(self._sides.codes), *eyeent.every_code(book)):
            self._remember(book, code)
        for code, said in eyeent_names.rows():
            self._remember(book, code)
            self._add(code, said)
        self._own_hurts = frozenset(code for code, _said in eyeent_names.rows() if code[0] in "ST")          # 角膜擦傷、牙齒斷裂：照病名，不照外傷的規則
        for key, members in self._members.items():
            for member in members:
                self._remember(book, member.code)
            self._add("@" + key, [catalog.GROUP[key].name, catalog.GROUP[key].english, *catalog.GROUP[key].aliases.split("、")])
        self._hurts = injuries.every_code()
        for code in (*self._hurts, *_B_OR_C, *tumours.every_code(), *surgical.every_code()):
            self._remember(book, code)
        for code in book.codes:
            if code.startswith(inner.FAMILIES):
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
        for code in ("I11.0", "I12.0", "I12.9", "I13.0", "I13.2", "E09.22", "E10.22", "E11.22", "E13.22", *(f"{kind}.{how}" for kind in ("E10", "E11", "E13") for how in (*_WITH_DIABETES.values(), "621")), "N90.4", *(f"I69.{kind}5{side}" for kind in "0123" for side in "149"), "M33.13", *(joined for _one, _other, joined, _dropped in _BOTH)):
            self._remember(book, code)
        for word, code in {**_IN_NOTES, **catalog.SURE, "pso": "L40.9"}.items():
            self._remember(book, code)
            self._words[word] = _entry("@" + group if (group := book.groups[book.row[code]]) and code != "L03.019" else code)
        for name in book.english:               # 「Ehlers-Danlos syndrome」也有人只寫人名
            if (found := _PEOPLE.match(name)) and (entry := self._bags.get(words.bag(found[0]))):
                self._words.setdefault(words.latin(found[1]).strip(), entry)
        #: 正式名稱表裡的縮寫屬於哪一科：取消勾選那一科時就不認
        self._owners = {name.lower(): owner for owner, tables in ((specialty.SKIN, (catalog.ALIASES,)), (specialty.GENERAL, (general.MEANS, general.ALIASES)))
                        for table in tables for names in table.values() for name in names.split("、") if _is_short(name) and name not in _EVERY_FIELD}
        self._short = {one.name: one.codes for one in book.more_short if one.name not in specialty.NOT_IN_NOTES} | catalog.SHORT
        for code in (*(code for codes in self._short.values() for code in codes), *shorthand.codes(), *places.ORGAN_CODES, *places.CODES, *_PAST.values(), "M33.90", "I35.0", "I25.10", "C44.99", *context.CODES, *(code for code in book.codes if code.startswith(("C44.13", "E10.")))):
            self._remember(book, code)
        self._grouped = {vague: key for vague, _codes, key in self._unsited}
        self._settled = {code: _entry("@" + group if (group := book.groups[book.row[code]]) else code) for code in context.CODES}
        self._maybe = self._less_sure(book)
        self._narrow = narrow.Narrower(book, self._names)
        self._kinds = frozenset(code for code in book.codes if code.startswith(kinds.PREFIXES))
        self._clinics = clinics.wordings()
        self._trimesters = clinics.trimesters(book)
        self._two_sides, self._eyes = clinics.two_sides(book), whole_note.eyes(book)
        for code in (*self._kinds, *visits.CODES, *stated.CODES, *aftercare.CODES, *whole_note.CODES, *germs.CODES, *by_book.CODES, *clinics.codes(self._trimesters), *(code for some in (self._two_sides, self._eyes) for both in some.values() for code in both)):
            self._remember(book, code)
        self._names |= {code: name for code, name in zip(book.codes, book.chinese, strict=True) if code[0] in "CM" and code not in self._names}       # 後面的步驟會自己組出代碼：名稱一定要查得到
        self._closer = Closer(book, self._narrow, self._names)              # 骨折、中毒這些：等 `Narrower` 建好才記名稱
        for code in self._closer.codes:
            self._remember(book, code)
        self._hurts = self._hurts | self._closer.hurts
        self._benign: frozenset[str] = frozenset()
        self._turns = self._turning(book)
        self._parts_of_names = frozenset(part for table in (self._bags, self._maybe) for name in table if " " in name and name.isascii() for part in name.split() if len(part) > 2)
        self._parts_by_length: dict[int, list[str]] = {}
        for part in sorted(self._parts_of_names):
            self._parts_by_length.setdefault(len(part), []).append(part)
        self._names_with: dict[str, list[str]] = {}
        for name in {name for table in (self._bags, self._maybe) for name in table if " " in name and name.isascii()}:
            for part in name.split():
                self._names_with.setdefault(part, []).append(name)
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
        del self._known                         # 只有整理的時候用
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
        return code.endswith("9") and (len(code) == 5 or code in self._unspecified) or code in inner.VAGUE

    @staticmethod
    def _rough(code: str, text: str = "") -> bool:
        """「皮膚癌」「皮膚型狼瘡」：旁邊寫了是哪一種時就用那一種。"""
        return code == "L93.0" and not re.search("DLE|discoid|圓盤", text, re.I) or code[:3] == "C44" and code[5:6] == "0"

    def _another_one(self, one: Finding, others: Sequence[str]) -> bool:
        """和同一類的那幾個是不同的病或不同的部位；只是寫得比較籠統的不算。"""
        def loose(code: str, text: str = "") -> bool:
            return self._vague(code) or code in self._no_site and any(other[:5] == code[:5] for other in (*others, one.code) if other != code) or code in ("L50.8", "L20.89", "L72.3") or self._rough(code, text)
        same = [code for code in others if code[:3] == one.code[:3]]
        if one.code == "B07.9" and "vulgaris" in one.text.lower() and same == ["B07.0"]:                 # 尋常疣和足底疣是兩種
            return True
        if self._sides.ours(one.code) and (not one.skin or one.code[:3] in ("H00", "H01", "H02")):
            return bool(same) and self._sides.another(one.code, same)
        if one.code[0] in "ST" and one.code in self._hurts:        # 兩處外傷：左膝、右膝
            return bool(same) and one.code not in same and not injuries.repeats(one.code, same) and not (one.code in self._unspecified and any(code[:5] == one.code[:5] and code not in self._unspecified for code in same))
        if one.code[:3] == "I69" or any(self._closer.mirrored(one.code, code) for code in same):       # 中風後的兩種後遺症；左右各一個
            return one.code not in same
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
        """病歷只寫了病名、沒寫細節時用哪一個：常用的、初期照護的（不是後遺症），再來是「未明示」的。"""
        def order(n: int) -> tuple:
            english = book.english[n]
            return (self._common.get(book.codes[n], 999), len(book.codes[n]) == 8 and book.codes[n][-1] != "A", bool(_WORSE.search(english)), "nspecified" not in english, len(re.findall(r"\bwith\b", english)),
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
        same_line = [*re.findall(r"[A-Za-z]{4,}", _PIECE.split(before)[-1])[-4:], *re.findall(r"[A-Za-z]{4,}", _PIECE.split(after)[0])[:4]]
        return any(self._misspelt_part(part.lower(), head) for part in same_line)        # 「heta stroke」是打錯的 heat stroke，不是中風

    def _misspelt_part(self, part: str, head: str) -> bool:
        """緊鄰的字誰都不認得，但和「同一個病名的另一個字」只差一個字母。"""
        if len(part) < 4 or not _LETTERS(part) or part in _ORDINARY or part in _ORDINARY_NEAR or part in self._vocabulary or words.root(part) in self._vocabulary or part in self._parts_of_names:
            return False
        near = {one for size in (len(part) - 1, len(part), len(part) + 1) for one in self._parts_by_length.get(size, ()) if _one_off(part, one)}
        if any(one in _ORDINARY_NEAR or one in _ORDINARY for one in near):
            return False
        mates = set(head.split())
        return any(mates <= set(name.split()) for one in near for name in self._names_with.get(one, ()))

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
        return fronts.unread(before, written)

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
        if len(word) < 5 or word in _ORDINARY or not _LETTERS(word) or root in self._vocabulary or word in self._vocabulary:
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
        if len(word) < 7 or not _LETTERS(word) or word in _ORDINARY or word in self._vocabulary or words.root(word) in self._vocabulary:
            return ()
        if word not in self._second_guesses:
            self._second_guesses[word] = tuple({words.root(one): one for size in (len(word) - 1, len(word), len(word) + 1)
                                                for one in self._by_length.get((word[0], size), ()) if _one_off(word, one)}.values())[:3]
        return self._second_guesses[word]

    def _paired(self, word: str, beside: Iterable[str]) -> str:
        """拼錯的字旁邊是病名的另一半：只差一個字母的只有一個，就是那一個。"""
        if len(word) < 4 or not _LETTERS(word) or word in _ORDINARY or word in self._vocabulary or words.root(word) in self._vocabulary:
            return ""
        near = {one for other in beside for one in self._partners.get(other, ()) if one[0] == word[0] and _one_off(word, one)}
        return near.pop() if len(near) == 1 else ""

    def _apart(self, written: str) -> bool:
        """「acne/rosacea」是兩個病：斜線兩邊各自都認得，而且不是同一類。"""
        found = [self._words.get(words.latin(part).strip()) or self._bags.get(words.bag(part)) for part in re.split(r"[/+]", written)]
        return all(found) and len({one.code[:3] for one in found if one}) > 1

    # ── 讀病歷 ──
    def _terms(self, clause: str, ticked: Sequence[str] = ()) -> list[tuple[int, int, _Entry]]:
        """這一句裡的診斷：（從哪裡, 到哪裡, 是什麼）；長的優先。`ticked`：這幾科自己的寫法也認。"""
        return list(self._terms_in(clause, tuple(ticked)))

    @once
    def _terms_in(self, clause: str, ticked: tuple[str, ...]) -> Sequence[tuple[int, int, _Entry]]:
        ours = [self._clinics[name] for name in ticked if name in self._clinics]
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
            if roots[n] not in self._vocabulary and not (b - a < 6 and _is_short(clause[a:b])) and (better := self._paired(lower[a:b], (*roots[max(n - 1, 0):n], *roots[n + 1:n + 2]))):
                roots[n] = better
        n = 0
        while n < len(spans):
            for size in range(min(_LONGEST, len(spans) - n), 0, -1):
                start, end = spans[n][0], spans[n + size - 1][1]
                text = " ".join(lower[a:b] for a, b in spans[n:n + size])
                if ours and (code := self._said_there(ours, text, roots[n:n + size])) and not re.search(r"[;:\n]", clause[start:end]) and clinics.usable(clause, start, end, ticked):
                    found.append((start, end, _Ours(code, False)))
                    n += size - 1
                    break
                entry = self._words.get(text) or (self._words.get(text.removesuffix("s")) if len(text) > 4 or clause[end - 1] == "s" and clause[start:end - 1].isupper() else None) or self._words.get(text.replace(" s ", " "))
                if not entry:                                   # 單複數、英式拼法、拼錯的字
                    entry = self._words.get(" ".join(roots[n:n + size]))
                if not entry and words.STOP.isdisjoint((roots[n], roots[n + size - 1])):
                    parts = roots[n:n + size] if len({*roots[n:n + size]}) == size else ()         # 「tinea pedis and tinea cruris」是兩個病
                    entry = self._bags.get(words.key(parts)) or (self._bags.get(words.key(words.spelled_out(parts))) if size > 1 and not words.SHORT.keys().isdisjoint(parts) else None)
                written = clause[start:end]
                if entry and size > 1 and entry.code[4:] == "22" and (apart := _DIABETIC_KIDNEY.fullmatch(written)) and _STAGE_NEXT.match(clause, end):
                    found.append((start, start + apart.end(1), _Entry("E11.9", False)))
                    entry = None
                if entry and size == 1 and (roots[n] in self._letters or text in everyday.WORDS) and text not in self._words and text.removesuffix("s") not in self._words:       # 「sclaes」是 scales，不是 SCLE；「candidate」不是念珠菌
                    entry = None
                if entry and " and " in text and text not in self._words and n + size < len(spans) and (
                        _ADJECTIVE.search(text) or lower[end:spans[n + size][0]].isspace() and self._bags.get(words.key(roots[n + size - 1:n + size + 1]))):       # 「asthma and allergic rhinitis」「hypertension and heart failure」
                    entry = None
                if entry and size > 1 and text not in self._slashed and re.search(r"[/+]", written) and self._apart(written):
                    entry = None
                if entry and size > 1 and _TAIL.search(written) and _NEXT_DISEASE.match(clause, end):       # 「MDD, recurrent UTI」
                    entry = None
                if entry and size > 2 and text not in self._words and _SAYS_NO.search(text):        # 「acute pancreatitis, no gallstone」不是膽石性的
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
                    if not any(taken[at:at + size]) and not _cuts(text, at) and not _cuts(text, at + size) and (entry := self._written(ours, words.clean(text[at:at + size]))) and not (text[at:at + size] == "色斑" and text[at - 1:at] in _COLOURS):
                        found.append((run.start() + at, run.start() + at + size, entry))
                        taken[at:at + size] = [True] * size
        found = [one for one in found if not re.match(r"(?:'s)?\s+signs?\b", clause[one[1]:], re.I)]                        # 「Darier sign(+)」不是 Darier 病
        found = [one for one in found if not (clause[one[0]:one[1]].lower() in ("fever sore", "fever & sore", "fever and sore", "fever, sore", "fever/sore") and re.match(r"\s*throat", clause[one[1]:], re.I))
                 and not (clause[one[0]:one[1]].lower() in _UPPER_MANY and not clause[one[0]:one[1]].rstrip("s").isupper())]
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

    def _written(self, ours: Sequence[Mapping[str, str]], said: str) -> _Entry | None:
        return next((_Ours(one[said], False) for one in ours if said in one), None) or self._words.get(said)

    @staticmethod
    def _said_there(ours: Sequence[Mapping[str, str]], text: str, roots: Sequence[str]) -> str:
        """這幾科自己的寫法裡，這幾個字是哪個代碼；和字的順序無關，縮寫也試展開的。"""
        tries = [text, " ".join(roots)]
        if len(roots) > 1 and len({*roots}) == len(roots) and words.STOP.isdisjoint((roots[0], roots[-1])):
            tries.append(words.key(roots))
            if not words.SHORT.keys().isdisjoint(roots):
                tries.append(words.key(words.spelled_out(roots)))
        return next((one[each] for one in ours for each in tries if each in one), "")

    @once
    def _all_guessed(self, clause: str) -> tuple[tuple[int, int, _Entry, bool], ...]:
        return tuple(self._guessed(clause))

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
                    if entry and (size > 2 and _SAYS_NO.search(lower[start:end]) or size == 1 and lower[start:end] in everyday.WORDS):
                        entry = None
                    if entry and not re.search(r"[,;:()\n]| / ", clause[start:end]) and not _VOLUME.fullmatch(clause[start:end]):
                        yield start, end, entry, changed
                        n += size - 1
                        break
                n += 1
        for run in places.HAN.finditer(clause):
            text, at = run[0], 0
            while at < len(text):
                size = next((size for size in range(min(_LONGEST * 2, len(text) - at), 2, -1) if not _cuts(text, at) and not _cuts(text, at + size) and words.clean(text[at:at + size]) in self._maybe), 0)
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
        clause = _RULE_OUT.sub(lambda m: " " * len(m[0]), clause)       # 斜線也是分隔，「r/o」會剩下「r」，不是右邊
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
            codes = list(dict.fromkeys((*(ours or ()), *named, *by_hand))) if specialty.SKIN in ticked else by_hand       # 沒勾皮膚科：照這一科的意思
            return sorted(codes, key=lambda code: specialty.SKIN not in specialty.of(code) or specialty.SKIN not in ticked), stated and len(codes) == 1
        if (written in specialty.NOT_IN_NOTES or len(written) == 2 and not ours) and not stated or re.match(r"\s*[:=]?\s*\d", clause[end:]):
            return [], False
        codes = specialty.wanted(ours or self._short[written], ticked if ours else [name for name in ticked if name != specialty.GENERAL])
        if ours and codes:                      # 我們自己整理的：有一種意思用得到，就把每一種都列出來
            codes = list(dict.fromkeys((*codes, *ours)))
        return codes, stated and len(codes) == 1 and specialty.SKIN in specialty.of(codes[0])

    def _clause(self, clause: str, ticked: Sequence[str] = specialty.DEFAULT, listed: bool = False, this_year: int = 0, assessed: bool = False, first: bool = False, gone: list[str] | None = None, genital: bool = False, settled: Mapping[str, str] = _NOTHING, drained: bool = False,
                story: fractures.Story = fractures.NOW) -> Iterable[Finding]:
        """一句話裡的診斷。`listed`：「A: 1. … 2. …」這一串診斷裡的一項。`assessed`：處置欄裡、「P:」之前的，單獨一個病名就是診斷。`first`：病史欄的一句。`gone`：寫著已經好了的，加進這裡。`settled`：這份病歷裡已經說明是哪一種意思的縮寫。`drained`：這一次有切開引流。"""
        whole, clause = clause, eyeent.hide(clause, "耳鼻喉" in ticked)           # OD、OS、OU 蓋住；`whole` 是原文
        listed = bool(phrases.LABEL.match(clause)) or listed
        eyes = "眼科" in ticked or "耳鼻喉" in ticked
        past = _PAST_LIST.match(clause)                             # 「PH: AS」：是診斷，但縮寫還是要問；「PH:」本身不是肺高壓
        body = past.end() if past else 0
        active = any(name in self._clinics for name in ticked)

        def named_as_such(start: int, end: int) -> bool:
            before = clause[:start]                                 # 「buttock abscess」：前面只寫部位也算
            listing = next((m.end() for m in reversed(list(_COMMA.finditer(clause, 0, start)))), 0) if clause[start:end].lower() in _LEADS and terms and terms[0][0] < start and _BEFORE_ALONE.fullmatch(clause[:terms[0][0]]) else 0
            before = before[listing:]                               # 「plantar wart R, callus L」：接在另一個診斷後面的
            place = _NEXT_WORD.match(clause, end)                   # 「SK face, nevus back」
            if specialty.SKIN not in ticked and assessed and _ARROW.match(clause, end) and _BEFORE_ALONE.fullmatch(before):       # 「2. DES OU → Diquas」
                return True
            if assessed and before.strip() and shorthand.meanings(clause[start:end], ticked) and _AFTER_ALONE.match(clause, end) and all(         # 「GU, DU」「H. pylori(+), DU」：前面也都是診斷
                    not (one := _MARK.sub("", part).strip()) or shorthand.meanings(one, ticked) or any(clause[a:b].startswith(one) for a, b, _entry in terms) for part in _LISTING.split(_MARK.sub(" ", before))):
                return True
            return listed or assessed and bool((_AFTER_ALONE.match(clause, end) or _TREATED.match(clause, end) or place and places.mentioned(place[1])) and (
                _BEFORE_ALONE.fullmatch(before) or len(before.split()) < 4 and not re.search(r"[,，;；:：()]", before) and places.mentioned(before)))

        def own_short(start: int, end: int) -> bool:
            """沒勾皮膚科時，這一科自己的縮寫寫在開頭（「moderate AD with agitation」「AS with uveitis」）。"""
            return specialty.SKIN not in ticked and bool(assessed or listed) and bool(_BEFORE_OURS.fullmatch(clause[:start]) and _AFTER_OURS.match(clause, end)) and bool(shorthand.meanings(clause[start:end], ticked))

        def with_side(start: int, end: int) -> bool:                # 「DNS to left」「CRVO with ME」「(NS OU, PSC OD)」
            if (behind := eyeent.until_side(whole, end)) > end and named_as_such(start, behind):
                return True
            behind = eyeent.beside(whole, clause, start, end, [one[0] for one in terms])
            return behind > 0 and (assessed or listed if behind == end else named_as_such(start, behind))

        def shown(start: int, end: int) -> bool:                    # 縮寫：病理報告裡的、寫「confirmed」的也確定是在說診斷
            return named_as_such(start, end) or own_short(start, end) or eyes and with_side(start, end) or first and bool(_BEFORE_ALONE.fullmatch(clause[:start]) and _AFTER_ALONE.match(clause, end)) or bool(_CONFIRMED.match(clause, end) or phrases.PATHOLOGY.match(clause))
        terms = [one for one in self._terms(clause, ticked) if one[0] >= body and not (clause[one[0]:one[1]] == "TENS" and phrases.abbreviation_of_something_else(clause, one[0], one[1]))]
        hurt = {(one.start, one.end): one for one in injuries.find(whole, story) if one.start >= body and not any(
            a <= one.start and one.end <= b and entry.code in self._own_hurts or a <= one.start and one.end <= b and b - a > one.end - one.start and entry.code[0] not in "STZ" and (entry.code[0] != "@" or entry.code[1] in "abcdefghijklmnop") for a, b, entry in terms)}
        if hurt:                                                    # 外傷有自己的規則，不從病名表找
            terms = sorted([*(one for one in terms if not any(one[0] < b and a < one[1] for a, b in hurt)), *((a, b, _INJURY) for a, b in hurt)], key=lambda one: one[0])
        grown = {(one.start, one.end): one for one in tumours.find(clause, specialty.SKIN in ticked) if one.start >= body}
        grown = {at: one for at, one in grown.items() if not any(a <= at[0] and at[1] <= b and (b - a > at[1] - at[0] or one.codes and entry.code[0] == "C" and entry.code[:3] != one.codes[0][:3]) and words.clean(clause[a:b]) in self._reviewed for a, b, entry in terms)}      # 逐條審過的病名：更長的、或是器官分得更準的
        if grown:                                                   # 器官、部位、轉移一起看，不從病名表找
            terms = sorted([*(one for one in terms if not any(one[0] < b and a < one[1] for a, b in grown)), *((a, b, _TUMOUR) for a, b in grown)], key=lambda one: one[0])
        inside = {(one.start, one.end): one._replace(codes=codes) for one in inner.find(clause, ticked) if one.start >= body and not any(one.start < end and start < one.end for start, end in grown) and not any(one.start < end and start < one.end and hit.codes[:1] and hit.codes[0][:3] == "M80" for (start, end), hit in hurt.items()) and (codes := [code for code in one.codes if code in self._names]) and not any(
            a <= one.start and one.end <= b and b - a > one.end - one.start and entry.code not in codes and entry.code[0] not in "@B" for a, b, entry in terms)}
        if inside:                                                  # 型別、輕重、併發症寫在前後的內科診斷
            left_over = [(a, start, _Entry("I10", False)) for a, b, entry in terms if entry.code[:3] in ("I11", "I12", "I13") for start, end in inside if a < start < b and not any(code[:2] == "I1" for code in inside[start, end].codes)]      # 「hypertension with CKD 3b」
            terms = sorted([*(one for one in terms if not any(one[0] < b and a < one[1] for a, b in inside)), *left_over, *((a, b, _INNER) for a, b in inside)], key=lambda one: one[0])
        if packs := {(one.start, one.end): one for one in eyeent.wholes(whole, "眼科" in ticked) if one.start >= body and (eyes or not any(one.start < end and start < one.end for start, end in (*grown, *inside)))}:
            terms = sorted([*(one for one in terms if not any(one[0] < b and a < one[1] for a, b in packs)), *((a, b, _Entry(one.codes[0], False) if one.codes[0][0] in "CDHMT" and len(one.codes) == 1 else _WHOLE) for (a, b), one in packs.items())], key=lambda one: one[0])
        clear = [(m.start(), m.end(), self._settled[settled[m[0]]]) for m in _ABBREVIATION.finditer(clause, body) if settled.get(m[0])] if settled else []
        clear = [one for one in clear if not any(a <= one[0] and one[1] <= b and b - a > one[1] - one[0] for a, b, _entry in terms)]
        terms = sorted([*(one for one in terms if not any(one[0] < b and a < one[1] for a, b, _entry in clear)), *clear], key=lambda one: one[0])
        known = {(a, b) for a, b, _entry in clear}
        unsure_at = phrases.Doubt(clause, terms).at

        def by_hand(start: int, end: int) -> bool:
            """正式名稱表也認得同一個縮寫時，兩種意思都要列；是更長的病名的一部分時不算。"""
            hand = self._by_hand(clause[start:end], ticked, bool(past) or shown(start, end) or unsure_at(start, end))
            if any((a, b) == (start, end) and hand == [entry.code] and self._owners.get(clause[a:b].lower(), specialty.SKIN) in ticked for a, b, entry in terms):
                return False                                        # 兩張表說的一樣：照一般的病名看
            return bool(hand) and not any(
                a <= start and end <= b and (b - a > end - start or entry.code[0] == "@") for a, b, entry in terms)

        short = [(m.start(), m.end()) for m in _ABBREVIATION.finditer(clause, body)
                 if sum(c.isupper() for c in m[0]) > 1 and (m[0] in self._short or shorthand.meanings(m[0], ticked))]
        short += [(m.start(), m.end()) for m in _ABBREVIATION.finditer(clause, body) if (m.start(), m.end()) not in short and phrases.only_meaning(clause, m.start(), m.end())]
        short = [(a, b) for a, b in short if (a, b) not in known and not any(start < b and a < end for start, end in inside)]
        short = [(a, b) for a, b in short if clause[a:b] in catalog.SHORT or phrases.only_meaning(clause, a, b) or by_hand(a, b)
                 or clause[a:b] in self._short and not any(start < b and a < end for start, end, _entry in terms)]
        short = [(a, b) for a, b in short if settled.get(clause[a:b]) != "" and not any(a < end and start < b for start, end in hurt) and not any(start <= a and b <= end and (end - start > b - a or entry is _TUMOUR) for start, end, entry in terms)]
        short = [(a, b) for a, b in short if not any(isinstance(entry, _Ours) and (start, end) == (a, b) for start, end, entry in terms)]
        terms = [(start, end, entry) for start, end, entry in terms if (start, end) not in short]
        for a, b, code in stated.found(clause, ticked, assessed or listed):
            if a >= body and not any(start <= a and b <= end and end - start > b - a and not (entry is _TUMOUR and code[:2] == "D1") for start, end, entry in terms):
                terms = [one for one in terms if one[1] <= a or b <= one[0]] + [(a, b, _Said(code, specialty.SKIN in specialty.of(code)))]
                short = [one for one in short if one[1] <= a or b <= one[0]]
        for a, b, code in (*kinds.found(clause), *(visits.found(clause) if visits.NAME in ticked or specialty.SKIN not in ticked and (assessed or listed) else ())):                      # 「heroin dependence」「right MCA infarct」
            if a >= body and not any(start < b and a < end for start, end in packs) and not any(start < b and a < end and end - start >= b - a and (" " not in entry.code or " " in code) and not (code[:2] == "F1" and (start, end) == (a, b) and entry.code[:3] == code[:3])
                                                                                                          for start, end, entry in terms):          # 公開資料把「cocaine use disorder」對到戒斷：同一種物質以組出來的為準
                terms = [one for one in terms if one[1] <= a or b <= one[0]] + [(a, b, _entry(code))]
                short = [one for one in short if one[1] <= a or b <= one[0]]
        terms.sort(key=lambda one: one[0])
        short = [(a, b) for a, b in short if not any(start < b and a < end for start, end in packs)]
        sides, details = self._read_sides(whole, terms, short, ticked)
        terms, short = [one for one in terms if one[:2] not in details], [one for one in short if one not in details]
        guesses = self._all_guessed(clause)
        misspelled = [(a, b) for a, b, _entry, changed in guesses if changed]           # 「diabtic neuropathy」：只認得 neuropathy，也不能確定
        longer = [(a, b, entry) for a, b, entry, changed in guesses if not changed]             # 較長的病名雖然只有一個來源，也比裡面那半個病名準
        terms = [(start, end, entry) for start, end, entry in terms
                 if entry is _TUMOUR or not any(a <= start and end <= b and b - a > end - start and self._family(guess) != self._family(entry) for a, b, guess in longer)]
        guessed = [(a, b, entry) for a, b, entry, _changed in dict.fromkeys(guesses)
                   if not any(start < b and a < end and (end - start >= b - a or found.code[:3] == entry.code[:3] or found is _TUMOUR) for start, end, found in terms)]
        every = sorted([*terms, *((a, b, _Entry("", False)) for a, b in short), *guessed], key=lambda one: (one[0], -one[1]))
        states = phrases.refused(clause, every, this_year)
        if stated.all_excluded(clause, [one[:2] for one in every]):
            states = {n: states.get(n) or DENIED for n in range(len(every))}
        for n, (start, end, entry) in enumerate(every):
            if stated.elsewhere(clause, start, end, entry.code, ticked):
                states[n] = SKIP
            elif not states.get(n) and stated.not_now(clause, start, end, entry.code):
                states[n] = DOUBTFUL
        each = {(start, end): [only] if (only := phrases.only_meaning(clause, start, end)) else self._meanings(clause, clause[start:end], end, ticked, True)[0] for start, end in short}
        named = [(start, end, entry.code or kinds.meant(clause, start, end, each.get((start, end), []))) for start, end, entry in every]
        suggested = kinds.refine(clause, named, self._kinds)
        finer = {one[:2]: more for one, more in zip(named, suggested, strict=True) if more}
        kind_words = {named[n][:2] for one, more in zip(named, suggested, strict=True) if more for n in more.also if named[n][2][:1] == one[2][:1] and named[n][2] not in more.codes}       # 「schizoaffective disorder, bipolar type」的 bipolar 說的是哪一型
        state = {(start, end): states.get(n, "") if states.get(n) == SKIP else {"skip": SKIP, "ask": DOUBTFUL}.get(eyeent.turned_down(clause, start, end, entry.code), states.get(n, "")) for n, (start, end, entry) in enumerate(every)}

        for start, end in short:
            written, doubt = clause[start:end], state[start, end].replace(TOLD, DOUBTFUL)
            if doubt == PAST and gone is not None:
                gone.append(written)
            if only := phrases.only_meaning(clause, start, end):
                codes, certain = [only], True
            else:
                codes, certain = self._meanings(clause, written, end, ticked, bool(past) or shown(start, end) or unsure_at(start, end))
                if one_kind := eyeent.which(whole, start, end, codes):
                    codes, certain = [one_kind], True
                certain = certain and (shown(start, end) or unsure_at(start, end))
            if doubt == SKIP or phrases.abbreviation_of_something_else(clause, start, end):
                continue
            where = self._beside(clause, every, next(n for n, one in enumerate(every) if one[:2] == (start, end)))
            for code in (self._sides.coded(codes[0], sides[start, end]) if len(codes) == 1 and (start, end) in sides and codes[0] in self._sides.kinds else codes):
                if (group := self._grouped.get(code)) and (placed := places.chosen(group, self._members[group], where)):         # 「IDN, nose」
                    code = placed
                code = self._closer.in_the_clause(code, clause, start, end, every, story.lefty)
                narrower, name = "", ""
                if (start, end) not in sides and (certain and specialty.SKIN not in ticked or len(codes) == 1 and code[0] in "GM"):       # 「PVD, OS」：左右寫了就用
                    narrower, name = self._narrow(code, self._around(clause, every, next(n for n, one in enumerate(every) if one[:2] == (start, end))))
                    code = narrower or code
                more = finer.get((start, end)) if len(codes) == 1 or (start, end, code) in named else None
                yield Finding(code, name or self._names[code], written, specialty.SKIN in specialty.of(code), unsure_at(start, end), doubt=doubt.replace(PAST, DOUBTFUL) or ("" if certain and not (more and more.clash) else DOUBTFUL),
                              quote=_quote(whole, start, end), finer=more)
        for start, end, entry in guessed:
            if state[start, end] != SKIP:
                yield Finding(entry.code, self._names[entry.code], clause[start:end], entry.skin, unsure_at(start, end), doubt=state[start, end].replace(PAST, DOUBTFUL).replace(TOLD, DOUBTFUL) or DOUBTFUL,
                              quote=_quote(whole, start, end))
        for n, (start, end, entry) in enumerate(terms):
            doubt = state[start, end]
            if (ours := isinstance(entry, _Ours)) and doubt in (SKIP, DENIED) and clinics.VISIT.match(entry.code) and not phrases.DENIES.search(clause[:start]):
                doubt = ""                                          # 「疫苗」「陰性」是看診目的的名稱
            if not doubt and inner.CURED.match(clause, end) and (entry.code == "B96.81" or entry is _INNER and inside[start, end].codes == ["B96.81"]):
                doubt = PAST
            if entry is _INJURY:
                yield from () if injuries.years_ago(clause, hurt[start, end], this_year) else self._hurt(clause, hurt[start, end], doubt, first, assessed or listed or bool(phrases.NUMBERED.match(clause)), unsure_at(start, end), specialty.SKIN in ticked)
                continue
            if entry is _INNER:
                if doubt != SKIP and (not doubt or not phrases.followed(clause, start)):
                    yield from self._inner(clause, (start, end), inside[start, end], doubt or ("" if inside[start, end].sure else DOUBTFUL), unsure_at(start, end), gone)
                continue
            if entry is _TUMOUR:
                if doubt == PAST and all(map(_POLYP.match, grown[start, end].codes)) and (assessed or listed) and specialty.SKIN not in ticked and _REMOVED_NOW.match(clause, end) and not _WHICH_YEAR.search(clause[end:]):
                    doubt = ""
                yield from self._grown(clause, grown[start, end], doubt, unsure_at(start, end))
                continue
            if entry is _WHOLE:
                if doubt != SKIP:
                    for code in packs[start, end].codes:
                        yield Finding(code, self._names[code], " ".join(whole[start:end].split()), False, unsure_at(start, end), doubt=doubt.replace(TOLD, DOUBTFUL).replace(PAST, DOUBTFUL) or ("" if packs[start, end].sure else DOUBTFUL), quote=_quote(whole, start, end))
                continue
            if isinstance(entry, _Said) and doubt == PAST and (entry.code[0] == "Z" or entry.code[-1] == "D" or _DONE_TO.search(clause[start:end])
                                                                or _POLYP.match(entry.code) and _REMOVED_NOW.match(clause, end) and not _WHICH_YEAR.search(clause[end:])):
                doubt = ""                                          # 「s/p …」是寫法的一部分；「Influenza B in 2023」「…, resolved」仍然是以前的病
            over = doubt == TOLD or doubt == PAST and bool(_ACUTE.match(entry.code))
            doubt = doubt.replace(TOLD, DOUBTFUL) or (DOUBTFUL if (start, end) in kind_words else "")
            if clause[start:end].lower() == "g6pd" and not (past or shown(start, end)):       # 「Dapsone after G6PD」說的是檢查
                continue
            if doubt == SKIP or clause[start:end].lower().replace("-", " ") in _ONLY_CAUSES or clause[start:end].lower() in _TESTS and _FINE.match(clause, end):
                continue
            if not doubt and (clause[start:end].lower() in _TESTS or not entry.skin and entry.code[:2] not in ("I1", "E1", "E7") and phrases.followed(clause, start) or not entry.skin and phrases.monitored(clause, start)):
                doubt = DOUBTFUL
            if not doubt and not ours and any(a <= start and end <= b and b - a > end - start for a, b in misspelled):
                doubt = DOUBTFUL
            unsure = unsure_at(start, end)
            written = clause[start:end]
            if doubt == PAST and gone is not None:
                gone.append(entry.code)
            if not doubt and written.lower() == "dermatitis" and _LOOKS_LIKE.search(clause[:start]):
                doubt = DOUBTFUL
            if written.isupper() and specialty.SKIN not in ticked and (theirs := shorthand.meanings(written, ticked)) and entry.code not in theirs:
                doubt = doubt or DOUBTFUL                       # 神經科的 AD 不是異位性皮膚炎
            if not ours and (owner := self._owners.get(written.lower())) and owner not in ticked:
                continue
            if re.match(r"\s*[:=]?\s*\d(?!\d*(?:\.\d+)?\s*\+?\s*(?:y|mo|wk|week|年|個月|[cm]m\b(?!\s*Hg)|[x×*]\s*\d))", clause[end:], re.I) and len(written) == 2 and written.isascii() and (not ours or " " in entry.code) and (start, end) not in known:       # 「BP 130/80」「PR: 80」
                continue
            if len(written) < 4 and written.isupper() and not ((start, end) in known and phrases.steady(clause, end)) and phrases.abbreviation_of_something_else(clause, start, end):
                continue
            numbered = bool(phrases.NUMBERED.match(clause))
            looks = not {written.lower(), written.lower().removesuffix("s")}.isdisjoint(self._symptoms) if not ours else bool(clinics.ALONE.match(entry.code))
            if (ours or active) and looks and clinics.ALONE.match(entry.code) and (listed or (assessed or first and entry.code[:3] == "Z32") and clinics.alone(clause, start, end)):
                looks = False
            looks = looks and not (isinstance(entry, _Said) and (assessed or listed))       # 整句寫法表裡的說法：診斷欄寫了就算
            if written == "色斑" and clause[max(start - 1, 0):start] in tuple("淺淡白紅紫深黑褐棕灰粉藍啡") or written == "色斑" and clause[end:end + 1] == "塊":       # 「淺色斑」是在描述顏色
                continue
            if written == "白斑" and _LIGHT.search(clause):            # 「白斑 照光中」是白斑症，不是在描述顏色
                looks = False
            if written == "化膿" and not doubt and not (drained or _DRAINED.search(clause)):        # 只是在描述；寫了切開引流才是膿瘍（使用者定案 2026-12-28）
                doubt = DOUBTFUL
            if re.match("abscess", written, re.I) and (drained or _DRAINED.search(clause)):
                looks = False
            if (looks or written.lower() in _CAPITALS and (start, end) not in known) and not (named_as_such(start, end) or unsure) or written.lower() in _CAPITALS and not written.isupper():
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
            if (" " in entry.code or written in context.OTHERWISE or written.lower() in context.OTHERWISE) and (only := settled.get(written, settled.get(written.lower(), settled.get(written.split()[0]) if " " in entry.code else None))) is not None:        # 病歷別處已經說明是哪一種
                if not only:                                        # 說的不是病：「PRP #3」「tetanus shot」
                    continue
                entry = self._settled[only]
            if " " in entry.code:                                   # 一個說法有好幾種可能：全部列出來給醫師選
                for code in entry.code.split():
                    yield Finding(code, self._names[code], written, specialty.SKIN in specialty.of(code), unsure, doubt=doubt.replace(PAST, DOUBTFUL) or DOUBTFUL, quote=_quote(whole, start, end), past=over)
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
            quote = _quote(whole, start, end) if doubt else ""
            if entry.code == "D17.9" and places.mentioned(clause):     # 「multiple lipomas, both arms」有寫部位
                place = "j"
            if place == "o" and not doubt and len(each := places.pressure_ulcers(self._members["o"], clause[end:])) > 1:
                for one, part in each:
                    narrower, name = self._narrow(one, part)
                    yield Finding(narrower or one, name or self._names[one], written, True, unsure)
                continue
            if place == "b" and (organ := places.inner_organ(clause, start, end)):        # 「SCC, lung」不是皮膚癌
                where = self._beside(clause, terms, n)
                organ = places.by_site(organ, where)
                narrower, name = self._narrow(organ, where)
                yield Finding(narrower or organ, name or self._names[organ], written, False, unsure, doubt=doubt.replace(PAST, DOUBTFUL), quote=quote)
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
            if own := self._sides.coded(code, sides[start, end]) if (start, end) in sides and code in self._sides.kinds else []:
                code, *also_there = own
            code = places.eyelid(places.genital(places.disc(places.cellulitis(code, where), where), where), where)
            if code[:3] in ("E10", "E11") and (kind_said := _diabetes_type(clause, start, end)) and f"E1{int(kind_said) - 1}{code[3:]}" in self._names:
                code = f"E1{int(kind_said) - 1}{code[3:]}"      # 「DM type 2, insulin dependent」是打胰島素的第二型
            if code[:3] == "N18" and (treated := _DIALYSIS.match(clause, end)) and not _NOT_YET.search(treated[0]):
                code = "N18.6"
            if not place and (kind := _KIND_AFTER.match(clause, end)) and (more := self._bags.get(words.bag(f"{written} {kind[1]}"))) and more.code[:3] == code[:3]:
                code = more.code                                # 「radiation dermatitis, acute」
            if code[:3] in ("I10", "E11", "E10", "N28", "D64", "D50") and not (active and code[:3] == "D50") and _PREGNANT.match(clause[end:]):
                continue                                        # 妊娠的高血壓、糖尿病、貧血是另外的代碼
            if not doubt and not unsure and (either := _B_OR_C.get(code)) and not (
                    _LASTING.search(written) or _LASTS_BEFORE.search(clause[:start]) or (lasts := _LASTS_AFTER.match(clause, end)) and not re.match(r"\s*(?![,，;；)）]|$|on\b|s/p|under|with|\d)\w", clause[lasts.end():])):       # 「B肝」沒寫慢性：列出來，不先勾（使用者定案 2026-12-26）
                for kind in either:
                    yield Finding(kind, self._names[kind], written, False, False, doubt=DOUBTFUL, quote=_quote(whole, start, end))
                continue
            if code:
                if doubt == PAST and _POLYP.match(code) and (assessed or listed) and specialty.SKIN not in ticked and _REMOVED_NOW.match(clause, end) and not _WHICH_YEAR.search(clause[end:]):       # 「sigmoid polyp s/p polypectomy, pending path」：這一次切的
                    doubt = ""
                if not doubt and (code[0] not in "@C" and _CHANGES.search(clause[:start]) and not (entry.code[:3] in _ALSO_INFECTED and _WITH_SECONDARY.search(clause[:start])) or not ours and places.by_cause(entry.code, clause[end:], clause[:start]) == entry.code and self._another(clause, terms, n, code)):
                    doubt = DOUBTFUL
                if _STROKE.match(code) and (doubt == PAST or not doubt and (_AFTER_IT.search(clause[:start]) or "bedridden" in clause.lower())):
                    if _PALSY.match(clause, end) or doubt == PAST and (_WHICH_YEAR.search(clause[:start] + clause[end:]) or _NO_TRACE.search(clause)):      # 「CVA with R hemiplegia 2 yrs ago」「2021 stroke」不是現在中風
                        yield Finding("Z86.73", self._names["Z86.73"], written, False, unsure)
                        continue
                    doubt = PAST
                if doubt == PAST:                               # 「lung cancer s/p op 2015」：以前得過的代碼也列，讓醫師選
                    doubt = DOUBTFUL
                    if before := next((past for now, past in _PAST.items() if code.startswith(now)), ""):
                        yield Finding(before, self._names[before], written, entry.skin, unsure, doubt=doubt, quote=_quote(whole, start, end))
                if code[:4] == "C50." and code[5:6] == "1" and _MAN.search(clause) and f"{code[:5]}2{code[6:]}" in self._names:
                    code = f"{code[:5]}2{code[6:]}"             # 男性乳癌
                around = self._around(clause, terms, n).replace("乳房外", "")
                code = self._closer.in_the_clause(code, clause, start, end, terms, story.lefty)
                narrower, name = ("", "") if own else self._narrow(code, around)
                if not own and not narrower and not doubt and not also_there and (both := self._closer.each_side(code, around)):
                    narrower, name, also_there = both[0], self._names[both[0]], both[1:]            # 沒有「雙側」的代碼：左右各一個
                more = finer.get((start, end)) if not unsure and code == entry.code else None
                if more and (more.codes == (narrower,) or narrower and narrower[:3] == more.codes[0][:3] and narrower[:2] != "F0"):
                    more = None
                if more and more.clash:
                    doubt = doubt or DOUBTFUL
                quote = _quote(whole, start, end) if doubt or code[:3] == "G81" else ""         # 偏癱：`_together` 要看是哪一側
                yield Finding(narrower or code, name or self._names[code], written, entry.skin, unsure, doubt=doubt, quote=quote, past=over, finer=more)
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

    def _inner(self, clause: str, at: tuple[int, int], one: inner.Found, doubt: str, unsure: bool, gone: list[str] | None) -> Iterable[Finding]:
        """`inner` 組出來的代碼。以前有的、別人說的照其他診斷的規則：只列出來。"""
        written, quote, codes = clause[slice(*at)], _quote(clause, *at) if doubt else "", one.codes
        if any(code[:3] == "N18" for code in codes) and (treated := _DIALYSIS.match(clause, at[1])) and not _NOT_YET.search(treated[0]):
            codes = ["N18.6" if code[:3] == "N18" else "I12.0" if code == "I12.9" else code for code in codes]
        if doubt == PAST and gone is not None:
            gone += codes
        for code in codes:
            if doubt == PAST and (before := next((past for now, past in _PAST.items() if code.startswith(now)), "")):
                yield Finding(before, self._names[before], written, False, unsure, doubt=DOUBTFUL, quote=quote)
            yield Finding(code, self._names[code], written, specialty.SKIN in specialty.of(code), unsure, doubt=doubt.replace(TOLD, DOUBTFUL).replace(PAST, DOUBTFUL), quote=quote, past=doubt == TOLD or doubt == PAST and bool(_ACUTE.match(code)), whole=True, better=better.Better(one.better, self._names[one.better], written) if one.better in self._names else None)
    def _read_sides(self, clause: str, terms: Sequence[tuple[int, int, _Entry]], short: Sequence[tuple[int, int]], ticked: Sequence[str]) -> tuple[dict[tuple[int, int], list[eyeent.Said]], set[tuple[int, int]]]:
        """眼、耳的病旁邊寫了哪一側、第幾期；沒有這種病就不用讀。"""
        kinds = self._sides.kinds
        every = [eyeent.Term(a, b, entry.code) for a, b, entry in terms]
        every += [eyeent.Term(a, b, next((code for code in (*self._by_hand(clause[a:b], ticked, True), *self._short.get(clause[a:b], ())) if code in kinds), "")) for a, b in short]
        return self._sides.read(clause, sorted(every)) if any(one.code in kinds for one in every) else ({}, set())

    def _hurt(self, clause: str, one: injuries.Injury, doubt: str, first: bool, assessed: bool, unsure: bool, ours: bool) -> Iterable[Finding]:
        """外傷：寫在診斷欄、或病史一開頭就寫的先勾；夾在敘述裡的列出來問。徵候欄只是描述，不算。"""
        status = bool(one.codes) and one.codes[0][0] == "Z" and one.codes[0][:3] != "Z87"
        if doubt == SKIP or not (assessed or first) or status and not assessed:      # 人工關節、截肢：病史裡提到的不必帶
            return
        if status and doubt not in (DENIED, FAMILY) or doubt == PAST and assessed and bool(one.codes) and all(code[0] == "S" and code[-1] in "AD" for code in one.codes):      # 「laceration s/p suture, f/u」；急診剛縫好的是 A
            doubt = ""
        sure = one.sure and (one.leads or assessed and one.placed)
        if not sure and not (assessed and (one.placed or one.leads)) and (one.weak or not one.leads) or one.weak and not assessed:      # 「避免抓傷」「傷口半年不會好」
            return
        doubt = doubt.replace(TOLD, DOUBTFUL).replace(PAST, DOUBTFUL) or ("" if sure else DOUBTFUL)
        for code in one.codes:
            yield Finding(code, self._names[code], clause[one.start:one.end], code[0] in "ST" and not (ours and _DEEP.match(code)), unsure, doubt=doubt, quote=_quote(clause, one.start, one.end) if doubt else "")

    def _settle(self, clause: str, found: Iterable[Finding]) -> list[Finding]:
        """同一句話寫的嵌頓、復發、穿孔、緩解…：換成說得完整的代碼。"""
        return surgical.settle(clause, list(found), self._names, lambda code, name, text, **more: Finding(code, name, text, False, own=True, **more))

    def _grown(self, clause: str, one: tumours.Tumour, doubt: str, unsure: bool) -> Iterable[Finding]:
        """內臟腫瘤。沒有復發、也沒在治療的，現在的和以前的代碼都列出來，不先勾（使用者定案 2026-12-28）。"""
        if doubt == SKIP:
            return
        if doubt == PAST and one.active:                            # 「s/p op 2018, liver mets 化療中」：還在治療
            doubt = ""
        elif one.treated and not doubt:
            doubt = PAST
        text, quote = clause[one.start:one.end], _quote(clause, one.start, one.end)
        if doubt == PAST and one.history:
            yield Finding(one.history, self._names[one.history], text, False, unsure, doubt=DOUBTFUL, quote=quote)
        doubt = doubt.replace(PAST, DOUBTFUL).replace(TOLD, DOUBTFUL) or (DOUBTFUL if one.ask else "")
        guess = _ONLY_SUSPECTED.search(clause, one.start)
        unsure = unsure or bool(guess and (guess.start() < one.end or re.search(r"(?:tumou?r|mass|lesion|nodule|lump|腫瘤|腫塊|結節)\s*$", text, re.I) and re.fullmatch(r"[\s,，(（:：]*(?:highly |most |strongly |clinically )?", clause[one.end:guess.start()], re.I)))       # 「left renal tumor, highly suspicious of RCC」
        for code in one.codes:
            yield Finding(code, self._names[code], text, False, unsure, doubt=doubt, quote=quote if doubt else "", own=True)

    def name(self, text: str, ticked: Sequence[str] = specialty.DEFAULT) -> list[str]:
        """打字搜尋用：這段字就是一個（或幾個）病名時是哪些代碼；只認得其中一小段、看不出來的回空的。"""
        found = self._settle(text, self._clause(f"A: {text}", ticked, True))
        if not found or any(one.doubt or one.unsure for one in found):
            return []
        left = text.lower()
        for one in found:
            left = left.replace(one.text.lower(), " ")
        left = re.sub("[左右雙兩]側|[左右雙兩]?[手腳足]?大?拇?[指趾]", " ", left)          # 「左側乳癌」「右腳大拇趾甲溝炎」：左右、手指腳趾不是看不懂的字
        left = " ".join(part for part in re.findall(r"[a-z]{2,}|[一-鿿]+", left) if not sites.from_english(part) and not sites.from_word(words.clean(part))[0] and part not in _PLAIN)
        return [one.code for one in self._together(found, ())] if len(left) * 2 < len(text) else []

    def read(self, history: str, signs: str = "", plan: str = "", have: Iterable[str] = (), today: date | None = None) -> list[Finding]:
        """可以新增哪些診斷，最該帶入的在前面。`have`：病人已經有的 ICD-10。"""
        return self.sort_out(history, signs, plan, have, today).found

    def sort_out(self, history: str, signs: str = "", plan: str = "", have: Iterable[str] = (), today: date | None = None,
                 ticked: Sequence[str] = specialty.DEFAULT) -> Reading:
        """讀病歷，分成確定有的、不確定的、寫沒有的。`ticked`：縮寫認哪幾科。"""
        try:
            return self._read(history, signs, plan, tuple(have), today, ticked)
        finally:
            forget()                            # 讀的時候記著的病歷文字，讀完就丟

    def warm_up(self, enough: Callable[[], bool] = lambda: False) -> None:
        """讀幾句編的病歷，常用的規則先編譯好；開程式一陣子之後在背景做，第一次按就和之後一樣快。
        一句一句來，中間讓一下；`enough`：醫師已經按了，剩下的不做。"""
        for ticked in (specialty.DEFAULT, (specialty.GENERAL,)):
            for note in _MADE_UP:
                if enough():
                    return
                self.sort_out(*note, ticked=ticked)
                time.sleep(0.03)

    def _read(self, history: str, signs: str, plan: str, have: Sequence[str], today: date | None, ticked: Sequence[str]) -> Reading:
        reading = self._sort_out(history, signs, plan, have, today, ticked)
        if specialty.SKIN in ticked:
            return reading
        reading = self._sure(reading, (history, signs, plan), ticked, same_way.whole_lines(plan, True, lambda said: self._terms(said, ticked)), lambda line: self._sort_out("", "", line, (), today, ticked))
        there = set(map(_dotted, have))                             # 換成別的代碼之後，可能又變成診斷欄已經有的那一個
        return reading._replace(found=[one for one in reading.found if one.code not in there]) if there else reading

    def _sort_out(self, history: str, signs: str = "", plan: str = "", have: Iterable[str] = (), today: date | None = None,
                 ticked: Sequence[str] = specialty.DEFAULT) -> Reading:
        """讀病歷，分成確定有的、不確定的、寫沒有的。`ticked`：縮寫認哪幾科。"""
        today = today or date.today()
        have = [_dotted(code) for code in have]
        aside: list[tuple[date, Finding]] = []
        others: list[Finding] = []
        always: list[Finding] = []
        dated: list[tuple[date, Finding]] = []
        fields = [(field, _LONG_RUN.sub(r"\1\1\1", _SPACES.sub("  ", unicodedata.normalize("NFKC", wordings.marks(text.replace("\r\n", "\n").replace("\r", "\n"))))))
                  for field, text in ((HISTORY, history), (SIGNS, signs), (PLAN, plan))]
        fields = [(field, same_way.settled(everyday.plain(text), field == PLAN, lambda said: self._terms(said, ticked))) for field, text in fields]
        fields = defined.spelled_out(fields, lambda said: self._terms(said, ticked))
        fields = [(field, phrases.plain_items(_tidied(clinics.tidied(stated.tidied(text, ticked, field == PLAN), ticked)))) for field, text in fields]
        undated = date.min if any(dates(text, today) for _field, text in fields) else today    # 完全沒有日期，就是這次寫的
        problem = 0
        decided = date.min                      # 處置欄、「A:」後面有確定的診斷：最近是哪一天寫的
        early: set[tuple[str, str]] = set()     # 現在病史、徵候裡寫的
        treated: set[str] = set()               # 診斷欄寫治療過、沒有復發的癌症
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
        story = fractures.story(fields[0][1], fields[1][1], fields[2][1], today, specialty.EMERGENCY in ticked)
        item_of: dict[str, set[int]] = {}       # 每個確定的診斷寫在診斷欄的第幾句
        impression: list[str] = []              # 診斷欄的每一句
        in_words: dict[str, Finding] = {}       # 診斷欄自己怎麼寫的
        own_symptoms: set[str] = set()          # 「1. Chronic cough 2. Allergic rhinitis」：自己一項的症狀，是另外一個問題
        asked_of: list[Finding] = []            # 「頭暈，r/o BPPV」的頭暈：皮膚科列出來
        complaints: list[Finding] = []          # 診斷欄整項只寫一個症狀的（急診的「胸痛」「昏厥」）
        vulva = bool(_VULVA.search(" ".join(text for _field, text in fields)))        # 「lichen sclerosus」寫在診斷欄，部位寫在徵候欄
        lesions: list[tuple[date, str]] = []                # 切片、切除的是哪一顆
        proofs: dict[date, set[str]] = {}                   # 哪一天的報告是哪一類腫瘤
        seen: dict[date, dict[str, list[str]]] = {}         # 哪一天的徵候、病史寫了什麼：診斷沒寫部位時看這裡
        itching: list[tuple[date, Finding]] = []            # 只寫「pruritus」的
        thought: set[tuple[date, str]] = set()              # 哪一天寫「clinically」什麼病
        reported: set[tuple[date, str]] = set()             # 哪一天的報告寫了哪個代碼
        stages: list[tuple[date, str]] = []                 # 哪一天寫了壓瘡第幾期（整句）
        opened = bool(_DRAINED.search(fields[2][1])) and not dates(fields[2][1], today)      # 處置欄寫了切開引流：這一次的膿瘍是診斷
        settled = context.meanings("\n".join(text for _field, text in fields), specialty.SKIN in ticked)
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
                    said = self._settle(clause, self._clause(clause, ticked, listed and numbered and not planned, today.year, field == PLAN and not planned, field == HISTORY, gone := [], vulva, settled, drained, story))
                    if (asked := same_way.asks_last(clause)) and same_way.one_disease(said):
                        said = self._settle(clause, self._clause(asked, ticked, listed and numbered and not planned, today.year, field == PLAN and not planned, field == HISTORY, gone := [], vulva, settled, drained, story))
                    last, never = same_way.marked_last(clause, [one for one in said if not one.doubt and not one.unsure])
                    if last:
                        said = [one._replace(doubt=DENIED if never else DOUBTFUL, quote=one.quote or clause.strip()[:60]) if one in last else one for one in said]
                    if field == PLAN and specialty.SKIN not in ticked and (only := same_way.elsewhere(clause, [one for one in said if not one.doubt])):
                        said = [one._replace(doubt=DOUBTFUL, quote=one.quote or clause.strip()[:60]) if one in only else one for one in said]
                    if diet := same_way.only_a_diet(clause, [one for one in said if not one.doubt]):
                        said = [one._replace(doubt=DOUBTFUL, quote=one.quote or clause.strip()[:60]) if one in diet else one for one in said]
                    if (field == PLAN or listed) and not planned:
                        impression.append(clause)
                        if (numbered or _ASKED.match(clause)) and not emergency.explained(clause):
                            own_symptoms |= {code for code, _said in emergency.among(clause)[:1]}
                        for complaint, words_of_it in emergency.among(clause):
                            complaints.append(Finding(complaint, self._names[complaint], words_of_it, False))
                        if _ASKS_BEHIND.search(clause):
                            asked_of += [Finding(code, self._names[code], said_so, False, doubt=DOUBTFUL, quote=clause.strip()[:60]) for code, said_so in emergency.among(clause)]
                        if specialty.SKIN not in ticked:
                            aside += [(day or undated, Finding(code, self._names[code], clause.strip(), False, doubt=DOUBTFUL, quote=clause.strip()[:60])) for code in emergency.in_doubt(clause)]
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
                        elif exam and specialty.SKIN not in ticked and _ONLY_SEEN.match(one.code):        # 「Little's area 血管擴張」「redundant skin」：在描述看到的
                            continue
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
                            if one.code not in in_words or one.finer and not in_words[one.code].finer:
                                in_words[one.code] = one
                            item_of.setdefault(one.code, set()).add(len(impression))
                            if (own := phrases.NUMBERED.match(clause) or _ASKED.match(clause)) and _OWN_SYMPTOM.match(one.code) and not emergency.explained(clause) and clause[own.end():].lower().lstrip().startswith(one.text.lower()) or one.code == "R45.851":
                                own_symptoms.add(one.code)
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
                        elif one.doubt == DOUBTFUL and (one.code[0] == "C" or one.code[:3] in ("D03", "D04")) and not planned and any(each.code[:3] in ("Z85", "Z86") for each in said):
                            treated.add(one.code)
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
        others, always, dated, aside = self._closer.whole_note([clause for each in seen.values() for clause in each.get(HISTORY, ())], impression, [clause for each in seen.values() for clauses in each.values() for clause in clauses],
                                                               story, today, Finding, (others, always, dated, aside), chosen, (chosen_on, written_on), early, specialty.SKIN in ticked)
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
        broad = {code[:3] for code in refuted if code[0] not in "RZ" and self._vague(code)}       # 診斷寫「not cellulitis」：病史裡腳的蜂窩性組織炎也不是
        no_longer = {one for one in early if one[0] in refuted or one[0][:3] in broad and one[0] not in chosen}                                  # 病史寫 psoriasis，診斷寫「eczema, not psoriasis」
        aside += [(day, one._replace(doubt=DOUBTFUL)) for day, one in dated if (one.code, one.text) in no_longer]
        dated = [(day, one) for day, one in dated if (one.code, one.text) not in no_longer]
        always, others = ([one for one in group if (one.code, one.text) not in no_longer] for group in (always, others))
        others = [one for one in others if one.code not in treated and not ((self._vague(one.code) or one.code[0] == "D") and any(code[:3] == one.code[:3] for code in treated))]                              # 診斷欄寫「s/p MRM, NED」：病史裡的同一個癌症也要問
        if any(code[0] == "D" for code in treated):                                             # 原位癌切掉了、沒有復發：病史寫的那一次也不先勾
            dated, always = [(day, one) for day, one in dated if one.code[:3] not in {code[:3] for code in treated if code[0] == "D"}], [one for one in always if one.code[:3] not in {code[:3] for code in treated if code[0] == "D"}]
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
        if specialty.SKIN not in ticked:                            # 病史先寫「Bipolar」、診斷寫「bipolar, depressed, moderate」：照診斷那一句
            others = [in_words[one.code]._replace(when=one.when) if one.code in in_words else one for one in others]
        this_visit_day = max((latest or date.min, *chosen_on.values()))
        this_time = {code for code, day in chosen_on.items() if day == this_visit_day}                                   # 這一次的診斷、處置寫到的
        rank = {one.code: (one.code in this_time, written_on.get(one.code, date.min)) for one in others}
        replaced = [one for one in others if one.code[:3] != "B18" and not self._vague(one.code) and any(                # 「PH: CKD stage 3」＋這一次「CKD stage 4」：照這一次的；都是病史就照日期近的
            two.code[:3] == one.code[:3] and not self._vague(two.code) and rank[two.code] > rank[one.code] for two in others)]
        others = [one for one in others if one not in replaced]
        clear = {one.code[:3] for one in (*others, *recent) if one.code in chosen and not one.unsure and not self._vague(one.code) and not _LOOSE.match(one.code)}        # 病史「asthma attack」、診斷寫了是哪一種
        if any(re.match(r"F3[23]\.(?!A)", code) for code in chosen):       # 病史「first depressive episode」、診斷寫了 MDD
            others = [one for one in others if one.code != "F32.A" or one.code in chosen]
        if specialty.SKIN not in ticked and any(code[:3] == "E66" for code in chosen):                   # 病史「體重過重」、診斷寫了 obesity
            others = [one for one in others if one.code[:3] != "E66" or one.code in chosen]
        others, recent = ([one for one in group if one.code in chosen or one.code[:3] not in clear or not (self._vague(one.code) or _LOOSE.match(one.code))] for group in (others, recent))
        minor += [one for one in replaced if one.code[:3] != "N18"]                                                      # 腎病以前的期別不必列
        sure, unsure = ([one for one in recent if one.unsure is kind] for kind in (False, True))
        if latest is not None and any(day >= latest for day in reports):                        # 病理報告出來了：r/o 不先勾
            unsure = []
        named = {code[:3]: code for code in chosen if not self._vague(code)}                    # 同一類兩個都很明確：診斷欄寫的優先（徵候欄的 dermographism 讓給 CSU）
        sure.sort(key=lambda one: named.get(one.code[:3], one.code) != one.code and one.code not in chosen)
        rough = {one.code for one in unsure if _SOME_CANCER.match(one.code) or any(one.code != other.code and one.text.lower() in other.text.lower() for other in unsure)}
        if unsure and unsure[0].code in rough:                                              # 「疑似皮膚癌」又寫「r/o BCC, nose」：先勾寫得明確的；「tinea」和「tinea corporis」也是
            unsure = sorted(unsure, key=lambda one: one.code[:3] != unsure[0].code[:3] or one.code in rough)
        stated_codes = [one.code for one in (*sure, *always, *others) if not one.unsure]
        ears, broad = eyeent.hearing(stated_codes), eyeent.rough(stated_codes)
        if ears or broad:                                                                       # 兩耳的聽力損失不同種；「白內障」又寫了核硬化
            sure, always, others = ([one._replace(code=ears[one.code], name=self._names[ears[one.code]]) if one.code in ears else one for one in group if one.code not in broad] for group in (sure, always, others))
            chosen = {*chosen, *ears.values()}
        apart = [*sure, *unsure[:1], *always, *others]
        parts = {one.code for one in (*sure, *always, *others) if (one.code not in chosen or _ONLY_LOOK.match(one.code)) and not _CHRONICUS.search(one.text) and not re.search("痘疤|acne scar", one.text, re.I) and context.is_part(one.code, [each.code for each in (*sure, *always, *others)])}
        if parts:                                                                               # 同一份病歷裡另一個病的表現：列出來就好
            minor += [one for one in apart if one.code in parts]
            apart = [one for one in apart if one.code not in parts]
        if aches := self._closer.only_aches(apart, chosen, [one for _day, one in aside], early):
            minor += aches
            apart = [one for one in apart if one not in aches]
        joined = self._together(apart, have)
        merged = {one.code for one in apart} - {one.code for one in joined}                     # 已經改用合併碼的，不再單獨列一次
        active = any(name in self._clinics for name in ticked)
        found = self._distinct([one for one in joined if not one.spare], have, active)
        written = {(one.code, one.text) for one in sure if one.skin and one.code in chosen} | {(one.code, one.text) for one in (*sure, *always, *others) if one.code[:3] == "B18"}      # B 肝、C 肝也是兩個病
        written |= {(one.code, one.text) for one in (*sure, *others) if one.code in chosen and self._sides.ours(one.code)}
        if specialty.SKIN not in ticked:                            # 其他科：同一類的兩個病各自是診斷欄的一項（「K86.0」「K86.81」）
            found += [one for one in joined if one.code in item_of and not one.unsure and not one.spare and not self._vague(one.code) and one.code not in {each.code for each in found}
                      and (same_ones := [each.code for each in found if each.code[:3] == one.code[:3] and not each.unsure]) and all(not self._vague(code) and code in item_of and item_of[code].isdisjoint(item_of[one.code]) for code in same_ones)]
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
                both = specialty.SKIN not in ticked and other and not one.spare and one.code in chosen and not self._vague(one.code) and one.code[4] in "23456"      # 診斷欄寫清楚的每一種都要（編碼指引 I.C.4.a）
                found.append(one._replace(spare=not both))
        found += self._spare([(today, one) for one in others if one.code[:3] in ("E10", "E11")], today, found, [*have, *merged])      # 糖尿病的第二種併發症
        found += self._spare([(today, one) for one in minor if not one.skin or one.code in parts], today, found, [*have, *merged])
        found += self._spare(sorted(dated, key=lambda one: one[0], reverse=True), latest, found, [*have, *merged])
        found += self._spare([(day, one._replace(when=f"{day:%Y/%m/%d}　{TOO_OLD}")) for day, one in sorted(older, key=lambda one: one[0], reverse=True)],
                             None, found, have)[:_MOST_OLD]
        if itching and not any(one.skin or re.search("prurit|癢", one.text, re.I) for one in found):                              # 只寫「pruritus」，沒有別的皮膚科診斷
            day, only = max(itching, key=lambda each: each[0])
            if day == max((day for day, _one in (*itching, *dated, *older)), default=day) or day == undated:
                found.append(only._replace(when="最近一次" if day == undated else f"最近一次　{day:%Y/%m/%d}", spare=any(one.skin and one.doubt == DOUBTFUL and not one.past for _day, one in aside)))
        found = self._offered(found, have)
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
        clearer: set[str] = set()                                   # 診斷欄寫「emphysema」、檢查寫「centrilobular emphysema」：勾清楚的那一個
        for kind in sorted({one.code[:3] for one in others if one.code in this_time - merged and not re.match("B9[5-7]", one.code) and not inner.covered(one.code, [each.code for each in found if not each.spare])} - {one.code[:3] for one in found if not one.spare} - {code[:3] for code in have}):
            # 這一次寫到的病，同一類的都被列到旁邊：勾這一次寫的；別處寫得更明確就勾那一個（「PH: DM nephropathy」＋「DM」）
            same_kind = [one for one in found if one.code[:3] == kind and not one.unsure and not one.skin]
            if pick := next((one for one in same_kind if one.code in this_time and not self._vague(one.code)), next(iter(same_kind), None)):
                found = [one._replace(spare=False) if one is pick else one for one in found]
                clearer.add(pick.code)
        if decided > date.min and specialty.SKIN not in ticked:     # 其他科：診斷欄已經有診斷時，只在病史、徵候欄提到的病列出來就好
            only_early = {code for code, _text in early} - {one.code for one in complaints}
            found = [one._replace(spare=True) if one.code in only_early and one.code not in clearer and one.code not in chosen and one.code not in this_time and not one.unsure else one for one in found]
        if story.visit == "D":                                      # 治療完來追蹤的病理性骨折、牙齒斷裂
            found = [one._replace(code=later, name=self._names[later]) if re.match(r"(?:M80|M84|S\d\d\.).*A$", one.code) and (later := f"{one.code[:-1]}D") in self._names else one for one in found]
        found = _once_each(found)
        if specialty.SKIN in ticked:                                # 化療、放療的代碼只給其他科
            found = [one for one in found if one.code not in ("Z51.0", "Z51.11")]
        if not any(re.match(r"C|D[04]", code) for code in (*have, *(one.code for one in found if not one.unsure))):       # 整份病歷沒有癌症：「RT」多半是右邊，「電療」是復健
            found = [one for one in found if one.code != "Z51.0"]
            found = [one._replace(spare=True) if one.code == "Z51.11" else one for one in found]
        known = {*have, *(one.code for one in found)}
        explained = any(one.code in chosen and not one.spare and not one.unsure and one.code[0] not in "RZ" and not _CARED.match(one.code) for one in found)
        for one in dict.fromkeys(complaints) if specialty.SKIN not in ticked else ():                       # 沒有別的診斷時，症狀就是診斷
            if specialty.SKIN not in ticked and one.code in own_symptoms and not any(each.code == one.code and not each.spare for each in found):
                found = [each for each in found if each.code != one.code]
                found.append(one)
                doubtful = [each for each in doubtful if each.code != one.code]
            elif one.code not in known:
                found.append(one._replace(spare=explained))
                doubtful = [each for each in doubtful if each.code != one.code]
        if any(one.code in ("L90.5", "L91.0") and not one.spare and not one.unsure for one in found):        # 「5 月車禍撕裂傷」來看疤：以前的傷只列出來
            found = [one._replace(spare=True) if one.code[0] == "S" and one.code[-1] == "A" and one.text not in fields[2][1] else one for one in found]
        if active or specialty.SKIN not in ticked:
            now = [[line for day, entry in entries(text, today) if day is None or day == visits for line in CLAUSE.split(entry) if line.strip()] for _field, text in fields]
            this = clinics.Visit(found, now, self._names, have, chosen, Finding("", "", "", False))
            found = clinics.settle(self._trimesters, self._two_sides, ticked, this)
            if specialty.SKIN not in ticked:
                this.found = aftercare.settle(this)
                found = whole_note.settle(this, self._eyes, today)
        elif any(one.code[:5] in ("I83.0", "L60.0", "L97.1", "L97.2", "L97.3", "L97.4", "L97.5") for one in found):          # 沒有靜脈曲張的鬱積性潰瘍；潰瘍多深
            now = [[line for line in CLAUSE.split(text) if line.strip()] for _field, text in fields]
            found = aftercare.stasis(clinics.Visit(found, now, self._names, have, chosen, Finding("", "", "", False)))
        if active or specialty.SKIN not in ticked:
            doubtful = [one for one in doubtful if one.code not in {each.code for each in found}]
        found = self._again(found, [*found, *doubtful, *rest[True]], [fields[2][1], fields[0][1], fields[1][1]], have, lambda line: self._terms(line, ticked))
        if settled.get("HIV") == "B20":                              # 「HIV(+)」、切片是卡波西肉瘤
            found = _once_each([one._replace(code="B20", name=self._names["B20"]) if one.code == "Z21" else one for one in found])
        if better.DIRECT and specialty.SKIN not in ticked:
            found = better.written_out(found, self._names)
        if found:
            this_note = ["\n".join(entry for day, entry in entries(text, today) if day is None or day == visits) for _field, text in fields]
            found = by_book.long_over(found, "\n".join(this_note))
            found = by_book.settle(found, "\n".join(this_note), this_note[0], self._names, have)
        if any(one.unsure for one in found) and all(one.unsure or one.spare for one in found):       # 只有懷疑的：官方規定先報症狀，把病史說的列出來
            now_said = [line for day, entry in entries(fields[0][1], today) if day is None or day == visits for line in CLAUSE.split(entry) if line.strip()]
            asked_of += [Finding(code, self._names[code], word, False, doubt=DOUBTFUL, quote=line) for code, word, line in emergency.heard(now_said)]
        if specialty.SKIN in ticked or asked_of:
            doubtful += [one for one in dict.fromkeys(asked_of) if one.code not in have and all(one.code != each.code for each in (*found, *doubtful))]
        found = [one for one in found if one.code not in have]       # 合併、換成細碼之後，可能又變成診斷欄已經有的那一個
        found, doubtful = germs.settle(found, doubtful, [(field == fields[0][0], line) for field, text in fields for day, entry in entries(text, today) if day is None or day == visits and day >= since for line in CLAUSE.split(entry) if line.strip()], lambda line: self._terms(line, ticked), today.year, self._names, have, Finding("", "", "", False))
        if specialty.SKIN not in ticked and own_symptoms:
            found = [one._replace(spare=False) if one.spare and not one.unsure and one.code in own_symptoms else one for one in found]
        if specialty.SKIN not in ticked:                            # 其他科：這一次的診斷放左邊大欄，不和過去病史排在一起
            here = max((one.problem for one in found), default=0) + 1
            day_of = f"最近一次　{decided:%Y/%m/%d}" if date.min < decided != undated else "最近一次"
            found = [one._replace(problem=here, when=one.when or day_of) if not one.problem and (not one.spare or one.code in this_time) else one for one in found]
        return Reading(found, doubtful[:_MOST_DOUBTFUL], rest[True])

    def _offered(self, found: Sequence[Finding], have: Iterable[str]) -> list[Finding]:
        """「病原」的代碼不能自己一個；兩個診斷官方有合起來的代碼時，附上「建議改成…」，不自己換。"""
        ready = [one.code for one in found if not one.spare and not one.unsure]
        changed = []
        for one in found:
            alone = "" if one.unsure else inner.lone_cause(one.code, [*ready, *have]) if not one.spare else one.code
            if one.code in ready and inner.covered(one.code, ready):
                one, alone = one._replace(spare=True), one.code
            changed.append(one if one.unsure or alone == one.code else one._replace(code=alone, name=self._names[alone]) if alone else one._replace(spare=True))
        for code, instead in inner.better(ready):
            if code in have:
                continue
            at = next(n for n, one in enumerate(changed) if one.code in (instead or ("J44.1",)))
            if instead:
                advice = better.Better(code, self._names[code], "＋".join(one.text for one in changed if one.code in instead), tuple(old for old in instead if old != changed[at].code))
            else:                           # J44.0 和 J44.1 可以並列：是加上，不是改掉
                advice = better.Better(changed[at].code, changed[at].name, changed[at].text, (), ((code, self._names[code]),))
            changed[at] = changed[at]._replace(better=advice)
        return [one if one.better or one.finer is None else one._replace(better=self._offer(one, one.finer)) for one in changed]

    def _offer(self, one: Finding, finer: kinds.Finer) -> better.Better | None:
        """病名旁邊寫了種類、嚴重度的。原來的代碼也在裡面時，是要加上另一個。"""
        first = one.code if one.code in finer.codes else finer.codes[0]
        also = tuple((code, self._names[code]) for code in finer.codes if code != first)
        return better.Better(first, self._names[first], one.text, finer.instead, also) if also or first != one.code else None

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
            alone = {how: code for code, how in _WITH_DIABETES.items()}               # 本來就有糖尿病的代碼：「DM, PAOD」只加 PAOD
            found = [one._replace(code=alone[one.code[4:]], name=self._names[alone[one.code[4:]]]) if one.whole and re.match(r"E1[013]\.", one.code) and one.code[4:] in alone and one.code[4:] not in before else one for one in found]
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
        for old, (new, why) in bones.joined([one.code for one in sure], self._names).items():
            second = next((one for one in sure if one.code == why), None)
            if why and not second:                                                  # 已經併到前一個病裡
                continue
            found = [one._replace(code=new, name=self._names[new], text=f"{one.text}＋{second.text}" if second else one.text) if one.code == old and not one.unsure else one for one in found if one is not second]
            sure = [one for one in found if not one.unsure]
        for closer, plain in _PLAINER:                                              # 後面那個寫得比較籠統，或是已經換掉的關節
            if any(re.match(closer, one.code) for one in sure):
                found = [one for one in found if not re.match(plain, one.code)]
        for one_code, other, joined, dropped in _BOTH:
            if one_code in codes and (second := next((one for one in sure if one.code == other), None)):
                found = [one._replace(code=joined, name=self._names[joined], text=f"{one.text}＋{second.text}") if one is second else one for one in found if not (dropped and one.code == one_code)]
                sure = [one for one in found if not one.unsure]
                codes = [*have, *(one.code for one in sure)]
        if any(one.code == "I11.9" for one in sure) and any(re.match("N18|I50", code) for code in codes):     # 「hypertensive heart disease, CKD」：心臟、腎臟的合併碼
            late = any(code in ("N18.5", "N18.6") for code in codes)
            new = "I11.0" if not any(code[:3] == "N18" for code in codes) else ("I13.2" if late else "I13.0") if any(code[:3] == "I50" for code in codes) else "I13.11" if late else "I13.10"
            found = [one._replace(code=new, name=self._names[new]) if one.code == "I11.9" and not one.unsure else one for one in found if one.code != "I10" or one.unsure]
            sure = [one for one in found if not one.unsure]
        kidney = max((code for code in codes if code.startswith("N18")), key=lambda code: code.replace("N18.9", ""), default="")      # 寫了 CKD 又寫 ESRD：看比較明確、比較後期的
        heart = next((code for code in codes if code.startswith("I50")), "")
        if not kidney and (joined := next((code for code in codes if re.match(r"E(?:09|1[013])\.22", code)), "")):      # 「DKD, HTN」：腎病寫在糖尿病的代碼裡
            kidney = joined
        late = kidney in ("N18.5", "N18.6")
        pressure = {(True, True): "I13.2" if late else "I13.0", (True, False): "I12.0" if late else "I12.9", (False, True): "I11.0"}.get((bool(kidney), bool(heart)), "")
        changes = {"I10": pressure, **({"E11.9": "E11.22", "E10.9": "E10.22", "E13.9": "E13.22", "E09.9": "E09.22"} if kidney else {})}
        if any(re.match(r"I1[0-3]", code) for code in have):
            changes["I10"] = ""
            found = [one for one in found if one.code != "I10"]
        because = {one.code: one.text for one in sure}
        if "Z86.73" in because and (weak := next((one for one in sure if one.code[:3] == "G81"), None)):      # 「old CVA with left hemiparesis」是中風後遺症
            kind = "0" if re.search(r"\bSAH\b|subarachnoid|蜘蛛膜", because["Z86.73"], re.I) else "1" if re.search(r"\bICH\b|ha?emorrhag|bleed|出血", because["Z86.73"], re.I) else "3"        # 出血和梗塞的後遺症是不同的代碼
            side = "I69.354" if re.search(r"\b(?:left|lt|l)\b|左", weak.text + weak.quote, re.I) else "I69.351" if re.search(r"\b(?:right|rt|r)\b|右", weak.text + weak.quote, re.I) else "I69.359"     # 沒寫慣用手時，左側算非慣用側
            side = f"I69.{kind}5{side[-1]}"
            found = [one._replace(code=side, name=self._names[side], text=f"{one.text}＋{weak.text}", finer=None) if one.code == "Z86.73" else one for one in found if one is not weak]
        together = []
        for one in found:
            new = "" if one.unsure else changes.get(one.code, "")
            if new:
                reason = "＋".join(dict.fromkeys(because.get(code, code) for code in ((kidney, heart) if one.code == "I10" else (kidney,)) if code))
                one = one._replace(code=new, name=self._names[new], text=f"{one.text}＋{reason}")
            together.append(one)
        return together

    def _distinct(self, found: Sequence[Finding], have: Iterable[str], active: bool = False) -> list[Finding]:
        """同一類只留一個，寫得比較明確的優先（CKD 和 ESRD 留 ESRD）。`active`：勾了 `clinics` 那幾科，有些分類底下是不同的病。"""
        taken = {code[:3] for code in have}
        kept: dict[str, Finding] = {}
        extra: list[Finding] = []
        for one in found:
            family = one.code[:6 if one.code[:3] in ("O30", "O99", "N13", "N39") else 5] if active and clinics.MANY_KINDS.match(one.code) else one.code[:3]
            if one.own and one.code not in have and (family not in taken or family in ("C77", "C78", "C79")):
                kept.setdefault(one.code, one)
                continue
            if one.code[:3] in taken:
                continue
            if family in kept and not one.unsure and (family == "I69" and one.code != kept[family].code or self._closer.mirrored(one.code, kept[family].code)):
                family = one.code                               # 中風的兩種後遺症；同一個病左右各一個代碼
            if family in kept and kept[family].unsure is not one.unsure:             # 「HZ; r/o PHN」：懷疑的不能把確定的換掉
                kept[family] = min(kept[family], one, key=lambda each: each.unsure)
            elif family not in kept or kept[family].code == "L89.90" or (self._vague(kept[family].code) or self._rough(kept[family].code, kept[family].text)) and not self._vague(one.code) and not self._rough(one.code, one.text):
                kept[family] = one
        for key, one in list(kept.items()):                          # 「breast cancer」和「left breast cancer, UOQ」：留寫得明確的
            if any(two.own and two is not one and two.unsure <= one.unsure and tumours.rougher(one.code, two.code) for two in kept.values()):
                del kept[key]
        if "K81" in kept and any(re.match(r"K80\.[0146]", one.code) for one in kept.values()):       # 「GB stone with cholecystitis, s/p LC, pathology: cholecystitis」
            del kept["K81"]
        if "K62" in kept and kept["K62"].code == "K62.1" and (polyp := next((key for key, one in kept.items() if one.code == "D12.6"), None)):      # 「rectal polyp, path: tubular adenoma」
            kept[polyp] = kept.pop("K62")._replace(code="D12.8", name=self._names["D12.8"])
        sides = {one.code[4] for one in found if one.code[:4] == "N63." and one.code[4] in "12"}
        for key, one in [(key, one) for key, one in kept.items() if one.code[:3] in ("C50", "D05", "D24")]:      # 「Rt breast mass, path: IDC」說的是同一顆
            if len(sides) == 1 and one.code in ("C50.919", "D24.9", "D05.10", "D05.90"):
                side = sides.copy().pop()
                code = one.code[:-1] + ("12"[side == "2"])
                kept[key] = one = one._replace(code=code, name=self._names[code])
            if not one.unsure and (len(sides) < 2 and (not sides or one.code[-1] in sides) or one.code == "D24.9"):
                for each in [each for each, lump in kept.items() if lump.code[:3] == "N63"]:
                    del kept[each]
        if any(one.code[0] == "C" and one.code[:3] != "C44" and _SQUAMOUS.search(one.text) for one in kept.values()) and (alone := kept.get("C44")) and (alone.code == "C44.92" or alone.code[:4] == "C44." and alone.code[-1] in "29" and not alone.own and alone.text.lower() in ("scc", "squamous cell carcinoma")) and _SQUAMOUS.search(alone.text):
            del kept["C44"]                                     # 「bx: SCC」＋「SCC, lower gingiva」說的是同一個
        for one in found:                                       # 同一類但確實是兩個病：「hypokalemia, hyponatremia」「CAD, old MI」
            there = [each for each in (*kept.values(), *extra) if each.code[:3] == one.code[:3]]
            if there and not one.unsure and one.code[:3] not in taken and all(not each.unsure and (inner.together(one.code, each.code) or one.text == each.text and one.whole and one.code != each.code) for each in there):
                extra.append(one)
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
        chosen = [*kept.values(), *extra]
        return [one for one in found if one in chosen] if extra else chosen
