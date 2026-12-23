"""從病歷文字（病史、徵候、處置）找出診斷，換成診斷碼。只讀文字，不碰醫院系統。

規則（使用者定案 2026-12-23）：
  * 高血壓、ESRD 這類過去病史：不管哪一天寫的都帶入。
  * 皮膚科診斷：只看最近日期那一段。確定的診斷全部帶入，再加 r/o；一整排 r/o 建議第一個；其餘的 r/o 和較早日期的皮膚科診斷也列出來，讓醫師自己勾。
  * 寫了日期而且超過三個月的皮膚科診斷不列；沒寫日期的都列。
  * 病史開頭沒有日期的皮膚科診斷，當成一直都有的病，也帶入。
  * 否認、no、(-)、已排除、家族史：不帶入。
  * 病人已經有同一類（代碼前三碼相同）的就不再加。
症狀、檢查、外傷史不算診斷；太容易和一般英文字混淆的縮寫（AS、ALL、PE…）不認。
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from collections.abc import Iterable, Sequence
from datetime import date
from functools import lru_cache
from typing import NamedTuple

from . import catalog, general, narrow, sites, words
from .book import Book, visit

HISTORY, SIGNS, PLAN = "病史", "徵候", "處置"


class Finding(NamedTuple):
    code: str
    name: str               # 正式中文名稱
    text: str               # 病歷裡寫的字
    skin: bool
    unsure: bool = False    # r/o、疑似
    spare: bool = False     # 同一排其他的 r/o、較早日期的皮膚科診斷：列出來，但不建議
    problem: int = 0        # 第幾個問題；同一個問題的鑑別診斷號碼相同，其他病史是 0
    when: str = ""          # 哪一次寫的


class _Member(NamedTuple):
    """部位診斷的其中一個代碼。"""
    code: str
    where: int              # 哪些部位（`sites` 的位元）
    either: int             # 同上，但沒寫左右時左右都算
    english: str


class _Entry(NamedTuple):
    """字典裡的一個詞：直接是代碼，或「@」加上部位診斷的字母。"""
    code: str
    skin: bool


# ── 哪些字不認 ──
_NEVER = frozenset("all ie pe ed dr gu du pu pd tn at an au pa cp ev rd sch net mac mono frequency urgency falls stent "
                   "smoking smoker tobacco pso nsd lap sob te ps gpt got cal sad cup pop bite burn mm nl "
                   "cancer tumor rash fever infection infestation overweight".split())
#: 徵候裡常拿來描述外觀的字：前面有「A:」「Imp」或 r/o 才當成診斷
_LOOKS = frozenset("blister scar ulcer abrasion bruise contusion laceration puncture callus freckles pruritus erythema keratosis "
                   "abscess milia milium striae edema nevus mole corn boil stye crabs petechiae petechia purpura papilloma ganglion lichenification dandruff cicatrix photosensitivity itching 搔癢 "
                   "comedone blackhead whitehead proteinuria hematuria ascites splenomegaly epistaxis vertigo 蛋白尿 血尿 腹水 脾腫大 流鼻血 眩暈".split())
#: 和一般的字或用藥寫法撞在一起的縮寫：要全部大寫，而且前面有「A:」「Imp」或 r/o
_CAPITALS = frozenset("bad hs ga ppd ten dress en pg lm tv iga igh lsa pws carp ffa edp dpn as mr ms mg ar cap age als".split())
_NOT_DIAGNOSES = re.compile(r"R(?!23\.[13])|T(?!69\.1|78\.[23])|[SVWXY~]|Z(?!94)|D3[7-9]|D4[0148]")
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
_SKIN = re.compile(r"[@L]|A46|A5[1-7]|A6[03]|B0[0-9]|B3[5-7]|B8[5-8]|C4[346A]|C84|D0[34]|D17|D18\.0[01]|D2[23]|I78\.1|I83|Q8[0-5]")
#: 感冒、腸胃炎這類短期的病，也只看最近日期
_SHORT = re.compile(r"A0|A4[019]|B34|J0|J1|J2[01]|K52|N10|N30\.0|N39\.0|H00|H10|H60|H66|U07")
#: 病歷只寫病名時，不要選到這些更嚴重或復發的代碼
_WORSE = re.compile(r"\bin (?:relapse|remission)|with coma|crisis or storm$|with .*crisis|orchitis|complications$")
#: 病歷裡寫這個字時的意思，和診斷碼快查的第一個結果不同
_IN_NOTES = {"dm": "E11.9", "皮膚癌": "C44.90", "skin cancer": "C44.90", "paronychia": "L03.019", "甲溝炎": "L03.019", "甲周炎": "L03.019", "urticaria": "L50.9", "蕁麻疹": "L50.9", "tinea": "B35.9", "wart": "B07.9", "verruca": "B07.9", "疣": "B07.9",
             "uremic pruritus": "L29.8", "herpes simplex": "B00.9", "chickenpox": "B01.9", "varicella": "B01.9", "水痘": "B01.9", "std": "A64", "性病": "A64", "phn": "B02.29", "postherpetic neuralgia": "B02.29",
             "hyperhidrosis": "L74.519", "多汗症": "L74.519", "hair loss": "L65.9", "掉髮": "L65.9", "dka": "E11.10", "vaginitis": "N76.0", "urethritis": "N34.2",
             "陰道炎": "N76.0", "尿道炎": "N34.2", "proteinuria": "R80.9", "hematuria": "R31.9", "ascites": "R18.8", "splenomegaly": "R16.1", "epistaxis": "R04.0", "vertigo": "R42", "蛋白尿": "R80.9", "血尿": "R31.9", "腹水": "R18.8", "脾腫大": "R16.1", "流鼻血": "R04.0", "眩暈": "R42",
             "secondary syphilis": "A51.39", "graves disease": "E05.00", "lung abscess": "J85.2", "肺膿瘍": "J85.2", "mumps": "B26.9", "腮腺炎": "B26.9"}
_SPECIFIC = re.compile(r"\bckd\W{0,3}(?:stage|st\.?|g|第)?\W{0,2}([1-5]|iv|v|i{1,3})\s?([ab])?\b", re.I)
_HEPATITIS = re.compile(r"(?<![a-z])([BC])\s*(?:型)?肝炎?", re.I)
_CKD = {"1": "N18.1", "i": "N18.1", "2": "N18.2", "ii": "N18.2", "3": "N18.30", "iii": "N18.30", "3a": "N18.31", "3b": "N18.32", "4": "N18.4",
        "iv": "N18.4", "5": "N18.5", "v": "N18.5"}

# ── 一段文字怎麼切 ──
_DATE = re.compile(r"[(\[]?\s*(?<!\d)(20\d\d|1[0-3]\d|9\d)\s*([/.\-])\s*(\d{1,2})\s*\2\s*(\d{1,2})(?!\d)\s*[)\]]?")
_INSIDE = re.compile(r"(?:\b(?:on|since|at|from|until|till|by|before|after|to)|[於从從自至到~～\-])\s*$", re.I)    # 句子裡提到的日期
_CLAUSE = re.compile(r"\n|;|；|。|(?<!\b[A-Z])\.(?=\s|$)|(?=\b(?:[SOAP]|imp|impression|dx|assessment|plan|ddx|d/d)\s*[:：])|(?=(?<![\w.])\d{1,2}[.)]\s*[A-Za-z一-鿿])", re.I)
_LABEL = re.compile(r"\s*(?:\d{1,2}[.)]\s*)?(?:A|imp(?:ression)?|dx|diagnosis|assessment|診斷|評估)\s*[:：]", re.I)
_UNSURE = re.compile(r"r\s*/\s*o\b|\brule[\s-]?out\b|\bsusp(?:ect(?:ed)?|\.)?(?![a-z])|\bd/?dx?\b|\bd/d\b|\bdifferential\b|\b(?:possible|possibly|probable|probably|likely|"
                     r"maybe|favou?r|consider)\b|疑似|懷疑|疑|可能|鑑別|待排除", re.I)
#: 這一句只是接著上一句寫鑑別診斷；有編號就是另一個問題
_GOES_ON = re.compile(r"\s*(?:r\s*/\s*o\b|rule[\s-]?out\b|d/dx?\b|ddx\b|vs\b|versus\b|susp|鑑別|疑|待排除)", re.I)
_VERSUS = re.compile(r"\bvs\.?(?![a-z])|\bversus\b", re.I)
_NOT_TO_COMMA = re.compile(r"\b(?:no|not|non|without|w/o|never|negative for|prevent|avoid|risk of)\b(?!\s+(?:\w+\s+)?(?:improv|chang|better|respon|effect|control))|無(?!菌)|沒有|並未|未曾", re.I)
_NOT_TO_END = re.compile(r"\b(?:den(?:y|ies|ied)|ruled out|family history|fhx?)\b|\b(?:mother|father|brother|sister|parents?|son|daughter)(?:'s\b|\s*[:(]|\s+(?:has|had|have|with|also)\b)"
                         r"|否認|已排除|家族|(?:父親|母親|爸爸|媽媽|父母|哥哥|弟弟|姊姊|妹妹|兒子|女兒)也?(?:有|患)", re.I)
_MINUS = re.compile(r"\s*:?\s*(?:\(\s*[-−–]\s*\)|[-−–](?=\s*(?:[,;/、，。]|$)))")
_AFTER_NO = re.compile(r"\s*(?:was |were |is |are )?(?:ruled out|excluded|negative)|\s*(?:已)?排除|\s*(?:exposure|contact|colonization|tender|knock|percussion|risk|surveillance|prophylaxis|(?:clinic|education|unit)\b)|\s*(?:接觸|暴露|敲痛|衛教|預防)|\s*(?:vaccin|screen|疫苗|篩檢)", re.I)
#: 這些字緊接在病名前面時是另一個病；合起來查不到代碼就不列，寧可漏掉也不要給錯的
_CHANGES = re.compile(r"(?:\b(?:gestational|neonatal|newborn|congenital|hereditary|familial|patholog(?:ic|ical)|juvenile|infantile|postpartum|puerperal|traumatic|tuberculous|malignant|"
                      r"secondary|autoimmune|pseudo|non|(?:drug|steroid|radiation|alcohol|chemo(?:therapy)?|exercise)[- ]?(?:induced|related|associated)?)|"
                      r"(?:妊娠|先天|新生兒|遺傳|家族|病理|繼發|續發|外傷|幼年|嬰兒|惡性|藥物|類固醇)(?:性|型|引起的?|誘發的?)?|接觸(?:到|過)?|\b(?:exposure to|exposed to|contact with))[\s\-]*$", re.I)
_PREGNANT = re.compile(r"\s*-?\s*(?:(?:with|in|during|of|related to)\s+)?pregnan|\s*(?:合併|併)?(?:懷孕|妊娠)", re.I)
#: 兩個診斷之間：後面的左右、部位說的是另一個病
_BETWEEN = re.compile(r"[,，、;；/+()（）]|\b(?:and|with|w/|plus|s/p)\b|及|與|合併|併")
#: 一般的英文字，不是拼錯的病名（chance fracture 不是 chancre）
_ORDINARY = frozenset("chance change changes scale scales scabs crust papers plague event wants warms prior acute lichens".split())
#: 這些字不會讓一般的病名變成別的病
_PLAIN = frozenset("acute chronic mild moderate severe recurrent persistent primary diffuse generalized localized disease disorder syndrome with without right left bilateral unspecified "
                   "type specified other infection infective infectious simple common adult senile history".split())
_SMALL = frozenset(("heel", "calf", "ankle"))
_WORD = re.compile(r"[a-z0-9]+")
_HAN = re.compile(r"(?:(?<![A-Za-z0-9])[A-Za-z0-9]{1,3}(?=[一-鿿]))?[一-鿿]+(?:[A-Za-z0-9]{1,3}[一-鿿]+)*")      # 「B型肝炎」「維生素D缺乏」
_PEOPLE = re.compile(r"([A-Z][a-z]+(?:-[A-Z][a-z]+)+)(?:'s)? (?:syndrome|disease)")
_LONGEST = 8                        # 一個診斷最多幾個英文字；中文最多幾個字是這個的兩倍


@lru_cache(maxsize=None)
def _entry(code: str) -> _Entry:
    """同一個代碼共用一份，少占記憶體。"""
    return _Entry(code, bool(_SKIN.match(code)))


def _dates(text: str, today: date) -> list[tuple[int, int, date]]:
    """每一段紀錄開頭的日期：（從哪裡, 到哪裡, 哪一天）。「on (2021/4/7)」是句子裡提到的，不算。"""
    found = []
    for match in _DATE.finditer(text):
        year = int(match[1]) + (1911 if int(match[1]) < 1000 else 0)
        try:
            day = date(year, int(match[3]), int(match[4]))
        except ValueError:
            continue
        marked = match[0].lstrip()[:1] in "([" or not text[:match.start()].rpartition("\n")[2].strip()
        if day <= today and marked and not _INSIDE.search(text[:match.start()]):
            found.append((match.start(), match.end(), day))
    return found


def _three_months_before(day: date) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - 3, 12)
    return date(year, month + 1, min(day.day, 28))


def _entries(text: str, today: date) -> Iterable[tuple[date | None, str]]:
    marks = _dates(text, today)
    if not marks:
        yield None, text
        return
    yield None, text[:marks[0][0]]
    for n, (_start, end, day) in enumerate(marks):
        yield day, text[end:marks[n + 1][0] if n + 1 < len(marks) else len(text)]


def _chinese_names(name: str) -> list[str]:
    """「疥癬(疥瘡)」兩個都是病名；「肛門搔癢症」也有人寫「肛門搔癢」。"""
    whole, inside = re.sub(r"\s*[(（][^)）]*[)）]", "", name), re.findall(r"[(（]([^()（）]+)[)）]", name)
    names = [name, whole, *(part for part in inside if len(part) > 1 and re.search(r"[瘡斑癬症病炎疹瘤癌疣瘍疾]$", part))]
    return [*names, *(one[:-1] for one in names if len(one) > 4 and one.endswith("症"))]


class Reader:
    """把整本診斷碼整理成「病歷上會寫的詞 → 代碼」。做好之後就不再需要 `Book`，只占一點記憶體。"""

    def __init__(self, book: Book) -> None:
        self._symptoms: set[str] = set(_LOOKS)
        self._names: dict[str, str] = {}                                    # 用得到的代碼 → 正式中文名稱
        self._words: dict[str, _Entry] = {}
        self._bags: dict[str, _Entry] = {}                                  # 官方英文索引，和字的順序無關
        self._common = {code: n for n, code in enumerate((*general.COMMON, *(c for c in catalog.COMMON if c[0] != "@")))}
        self._members = {key: [_Member(book.codes[n], book.sites[n], sites.from_english(book.english[n] + " bilateral"), book.english[n])
                               for n in rows if visit(book.codes[n]) in ("", "A")] for key, rows in book.members.items()}
        for key, members in self._members.items():
            for member in members:
                self._remember(book, member.code)
            self._add("@" + key, [catalog.GROUP[key].name, catalog.GROUP[key].english, *catalog.GROUP[key].aliases.split("、")])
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
        for code in ("I11.0", "I12.0", "I12.9", "I13.0", "I13.2", "E09.22", "E10.22", "E11.22", "E13.22"):
            self._remember(book, code)
        for word, code in {**_IN_NOTES, **catalog.SURE, "pso": "L40.9"}.items():
            self._remember(book, code)
            self._words[word] = _entry(code)
        for name in book.english:               # 「Ehlers-Danlos syndrome」也有人只寫人名
            if (found := _PEOPLE.match(name)) and (entry := self._bags.get(words.bag(found[0]))):
                self._words.setdefault(words.latin(found[1]).strip(), entry)
        self._narrow = narrow.Narrower(book, self._names)
        self._turns = self._turning(book)
        # 拼錯時拿來比對的字，照第一個字母分
        self._vocabulary = {words.root(part) for text in (*self._words, *self._bags) if text.isascii() for part in text.split()}
        self._vocabulary.update(part for line in book.latin_text for part in line.split())
        self._skin_words: dict[str, list[str]] = {}
        for part in sorted({part for table in (self._words, self._bags) for text, entry in table.items() if entry.skin and text.isascii()
                            for part in text.split() if len(part) > 4}):
            self._skin_words.setdefault(part[0], []).append(part)
        self._guesses: dict[str, str] = {}

    # ── 字典 ──
    def _remember(self, book: Book, code: str) -> None:
        self._names[code] = book.chinese[book.row[code]]

    def _add(self, code: str, names: Iterable[str]) -> None:
        for name in names:
            key = words.clean(name) if not name.isascii() else words.latin(name).strip()
            for word in (key, f"{key}ncer") if key.endswith(" ca") else (key,):              # lung ca = lung cancer
                if len(word) > 1 and word not in _NEVER:
                    self._words.setdefault(word, _entry(code))
                    if word.isascii():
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

    def _turning(self, book: Book) -> dict[str, set[str]]:
        """哪些字接在一般的病名旁邊，就變成另一類的病（heat + stroke、larynx + abscess）：病名和那個字的開頭 → 哪幾類。"""
        turns: dict[str, set[str]] = {}
        heads = {bag: self._members[entry.code[1:]][0].code[:3] if entry.code[0] == "@" else entry.code[:3] for bag, entry in self._bags.items() if " " not in bag}
        for bag, code in book.by_term.items():
            parts = bag.split()
            if 1 < len(parts) < 4:
                for head in parts:
                    if head in heads:
                        for part in parts:
                            if part != head and len(part) > 3 and part not in _PLAIN:
                                turns.setdefault(f"{head} {part[:5]}", set()).add(code[:3])
        return {pair: families for pair, families in turns.items() if heads[pair.split()[0]] not in families}

    def _another(self, clause: str, start: int, end: int, code: str) -> bool:
        """只認得後半個病名，前面那個字其實讓它變成別的病；查不到完整的，寧可不列。"""
        head = words.bag(clause[start:end])
        if " " in head:
            return False
        near = [*re.findall(r"([A-Za-z]{4,})[\s\-]*$", clause[:start]), *re.findall(r"^\s*(?:-|of(?: the)?)\s+([A-Za-z]{4,})", clause[end:])]
        return any(not sites.from_english(part.lower()) and code[:3] not in self._turns.get(f"{head} {words.root(part.lower())[:5]}", {code[:3]}) for part in near)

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

    def names(self, codes: Sequence[str]) -> dict[str, str]:
        """這些代碼的正式中文名稱；查不到的是空字串。病歷很少寫到的代碼要重新打開整本才查得到。"""
        if not all(code in self._names for code in codes):
            book = Book()
            self._names.update({code: book.chinese[book.row[code]] if code in book.row else "" for code in codes})
        return {"": ""} | {code: self._names[code] for code in codes}

    def _spelled(self, word: str) -> str:
        """拼錯的皮膚科病名改成對的；不是很像就不動。"""
        root = words.root(word)
        if len(word) < 5 or word in _ORDINARY or not word.isalpha() or root in self._vocabulary or word in self._vocabulary:
            return root
        if word not in self._guesses:
            near = [one for one in self._skin_words.get(word[0], ()) if abs(len(one) - len(word)) < 3]
            self._guesses[word] = next(iter(difflib.get_close_matches(word, near, 1, 0.9 if len(word) < 7 else 0.84)), root)
            self._guesses[word] = words.root(self._guesses[word])
        return self._guesses[word]

    # ── 讀病歷 ──
    def _terms(self, clause: str) -> list[tuple[int, int, _Entry]]:
        """這一句裡的診斷：（從哪裡, 到哪裡, 是什麼）；長的優先。"""
        found: list[tuple[int, int, _Entry]] = []
        lower = "".join(unicodedata.normalize("NFKD", c)[0] if "À" <= c <= "ɏ" else c for c in clause).lower()      # Sjögren → sjogren
        lower = re.sub(r"(?<=[a-z])['’`]s\b", "  ", lower)                                                          # Wilson's → wilson
        for match in _SPECIFIC.finditer(clause):
            stage = _CKD.get(match[1].lower() + (match[2] or "").lower()) or _CKD[match[1].lower()]
            if stage in self._names:
                found.append((match.start(), match.end(), _Entry(stage, False)))
        for match in _HEPATITIS.finditer(clause):
            found.append((match.start(), match.end(), _Entry("B18.1" if match[1].upper() == "B" else "B18.2", False)))
        spans = [(m.start(), m.end()) for m in _WORD.finditer(lower)]
        roots = [self._spelled(lower[a:b]) for a, b in spans]
        n = 0
        while n < len(spans):
            for size in range(min(_LONGEST, len(spans) - n), 0, -1):
                start, end = spans[n][0], spans[n + size - 1][1]
                text = " ".join(lower[a:b] for a, b in spans[n:n + size])
                entry = self._words.get(text) or (self._words.get(text.removesuffix("s")) if len(text) > 4 else None) or self._words.get(text.replace(" s ", " "))
                if not entry:                                   # 單複數、英式拼法、拼錯的字
                    entry = self._words.get(" ".join(roots[n:n + size]))
                if not entry and words.STOP.isdisjoint((roots[n], roots[n + size - 1])):
                    parts = roots[n:n + size]
                    entry = self._bags.get(words.key(parts)) or (self._bags.get(words.key(words.spelled_out(parts))) if size > 1 and not words.SHORT.keys().isdisjoint(parts) else None)
                written = clause[start:end]
                if entry and not re.search(r"[,;:()\n]", written) and (len(text) > 2 or text == "dm" or written.isupper() or written == "Af"):
                    found.append((start, end, entry))
                    n += size - 1
                    break
            n += 1
        for run in _HAN.finditer(clause):
            text, at = run[0], 0
            while at < len(text):
                for size in range(min(_LONGEST * 2, len(text) - at), 1, -1):
                    entry = self._words.get(words.clean(text[at:at + size]))
                    if entry:
                        found.append((run.start() + at, run.start() + at + size, entry))
                        at += size - 1
                        break
                at += 1
        found.sort(key=lambda one: (one[0], -one[1]))
        kept: list[tuple[int, int, _Entry]] = []
        for one in found:
            if not kept or one[0] >= kept[-1][1]:
                kept.append(one)
        return kept

    def _placed(self, key: str, clause: str) -> str:
        """要選部位的診斷：句子裡有寫部位就用那個部位，沒有就用「未明示部位」；外傷沒寫部位就不帶。"""
        text = re.sub(r"\b(?:rt|r't|r)\b(?!\s*/)\.?", "right", re.sub(r"\b(?:lt|l't|l)\b(?!\s*/)\.?", "left", clause.lower()))
        text = re.sub(r"\b(back|forearm|shin|cheek|hand|leg|thigh|ear|toe|finger|buttock|arm|knee|elbow)s\b", r"\1", text).replace("shin", "lower leg")
        text = re.sub(r"(?<!upper )(?<!lower )\bback\b", "upper back", text)
        wanted, either = sites.from_english(text), sites.from_english(text + " bilateral")
        for part in _HAN.findall(clause):
            for size in range(min(5, len(part)), 0, -1):
                hits = [hit for at in range(len(part) - size + 1) if (hit := sites.from_word(words.clean(part[at:at + size]))[1])]
                if hits:
                    either |= hits[0]
                    wanted |= hits[0] if re.search("[左右雙]", part) or hits[0].bit_count() == 1 else 0
                    break
        members, said = self._members[key], frozenset(text.split())

        def unsaid(english: str) -> tuple[int, int]:
            """名稱裡的足跟、小腿肚這種小地方：病歷沒寫的越少越好，有寫的越多越好。"""
            small = _SMALL.intersection(re.findall("[a-z]+", english))
            return len(small - said), -len(small & said)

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

    @staticmethod
    def _around(clause: str, terms: Sequence[tuple[int, int, _Entry]], n: int) -> str:
        """這個診斷旁邊、說的是它的文字：前後到標點或下一個診斷為止；後面只寫左右、分期的小段也算。"""
        start, end, _entry = terms[n]
        before = _BETWEEN.split(clause[terms[n - 1][1] if n else 0:start])[-1]
        first, *rest = _BETWEEN.split(clause[end:terms[n + 1][0] if n + 1 < len(terms) else len(clause)])
        if not rest and n + 1 < len(terms) and first.strip():       # 「CTS right knee OA」：中間的字不知道是說哪一個
            first = ""
        while rest and narrow.only_details(rest[0]) and (len(rest) > 1 or n + 1 == len(terms)):
            first += " " + rest.pop(0)
        return f"{before} {clause[start:end]} {first}"

    def _clause(self, clause: str) -> Iterable[Finding]:
        """一句話裡的診斷。"""
        labelled, versus, first = bool(_LABEL.match(clause)), _VERSUS.search(clause), _UNSURE.search(clause)
        ends = [m.start() for m in re.finditer(r"[,，、]", clause)]
        denied = [(m.start(), next((end for end in ends if end > m.end()), len(clause))) for m in _NOT_TO_COMMA.finditer(clause)]
        listed = [(m.start(), len(clause)) for m in _NOT_TO_END.finditer(clause)]        # 「否認 DM, HTN, CKD」整串都沒有
        terms = self._terms(clause)
        gone = {n for n, (start, end, entry) in enumerate(terms)
                if any(a <= start < b for a, b in (*denied, *listed)) or _MINUS.match(clause, end) or _AFTER_NO.match(clause, end)}
        for n in sorted(gone, reverse=True):                    # 「DM/HTN(-)」是兩個都沒有
            if _MINUS.match(clause, terms[n][1]) and n and re.fullmatch(r"\s*[/、]\s*", clause[terms[n - 1][1]:terms[n][0]]):
                gone.add(n - 1)
        for n, (start, end, entry) in enumerate(terms):
            if n in gone:
                continue
            unsure = bool(versus or first and first.start() < start or re.match(r"\s*\(?[?？]", clause[end:]))
            written = clause[start:end]
            if re.match(r"\s*[:=]?\s*\d", clause[end:]) and len(written) == 2:       # 「BP 130/80」「PR: 80」
                continue
            looks = not {written.lower(), written.lower().removesuffix("s")}.isdisjoint(self._symptoms)
            if (looks or written.lower() in _CAPITALS) and not (labelled or unsure) or written.lower() in _CAPITALS and not written.isupper():
                continue
            if written.lower() == "pso" and written != "PsO":       # 只有這種大小寫是乾癬
                continue
            place = entry.code[1:] if entry.code.startswith("@") else "k" if entry.code == "L03.019" else ""      # 甲溝炎沒寫哪一指就算手指
            code = self._placed(place, clause if entry.code[0] == "@" or re.search(r"toe|趾", clause, re.I) else clause + " finger") if place else entry.code
            if code[:3] in ("I10", "E11", "E10", "N28", "D64", "D50") and _PREGNANT.match(clause[end:]):
                continue                                        # 妊娠的高血壓、糖尿病、貧血是另外的代碼
            if code and (code[0] in "@C" or not _CHANGES.search(clause[:start])) and not self._another(clause, start, end, code):
                narrower, name = self._narrow(code, self._around(clause, terms, n))
                yield Finding(narrower or code, name or self._names[code], written, entry.skin, unsure)

    def read(self, history: str, signs: str = "", plan: str = "", have: Iterable[str] = (), today: date | None = None) -> list[Finding]:
        """可以新增哪些診斷，最該帶入的在前面。`have`：病人已經有的 ICD-10。"""
        today = today or date.today()
        others: list[Finding] = []
        always: list[Finding] = []
        dated: list[tuple[date, Finding]] = []
        fields = [(field, unicodedata.normalize("NFKC", text.replace("\r\n", "\n").replace("\r", "\n")))
                  for field, text in ((HISTORY, history), (SIGNS, signs), (PLAN, plan))]
        undated = date.min if any(_dates(text, today) for _field, text in fields) else today    # 完全沒有日期，就是這次寫的
        problem = 0
        for field, text in fields:
            for day, entry in _entries(text, today):
                same = False                    # 上一個皮膚科診斷是不是同一個問題
                for clause in filter(str.strip, _CLAUSE.split(entry)):
                    same = same and bool(_GOES_ON.match(clause))
                    for one in self._clause(clause):
                        if one.skin or one.unsure:
                            problem += not (same and one.unsure)
                            one, same = one._replace(problem=problem), True
                        if not one.skin and not one.unsure and not _SHORT.match(one.code):
                            others.append(one)
                        elif one.skin and day is None and field == HISTORY and not one.unsure:
                            always.append(one._replace(when="過去病史"))
                        else:
                            dated.append((day or undated, one))
        since = _three_months_before(today)
        dated = [(day, one) for day, one in dated if day >= since or day == date.min]
        latest = max((day for day, _one in dated), default=None)
        dated = [(day, one._replace(when="沒有寫日期" if day == date.min else ("最近一次" if undated == today else f"最近一次　{day:%Y/%m/%d}") if day == latest else f"{day:%Y/%m/%d}") if one.problem else one)
                 for day, one in dated]
        recent = [one for day, one in dated if day == latest]
        sure, unsure = ([one for one in recent if one.unsure is kind] for kind in (False, True))
        found = self._distinct(self._together([*sure, *unsure[:1], *always, *others], have), have)
        return found + self._spare(sorted(dated, key=lambda one: one[0], reverse=True), latest, found, have)

    @staticmethod
    def _spare(dated: Sequence[tuple[date, Finding]], latest: date | None, found: Sequence[Finding], have: Iterable[str]) -> list[Finding]:
        """沒有建議、但也寫在病歷裡的，由近到遠。同一類的不同診斷都列；已經有同一類的，就不再列「未明示」的。"""
        known, spare = [*have, *(one.code for one in found)], []
        for day, one in dated:
            vague = (one.code.endswith("9") and one.code[0] not in "CD" and any(code[:3] == one.code[:3] for code in known)
                     or one.code == "L30.9" and any(code[:2] == "L2" for code in known)
                     or one.code[:3] == "L29" and any(code[0] == "L" for code in known))
            if one.code not in known and not vague and (day == latest or not _SHORT.match(one.code)):
                spare.append(one._replace(spare=True))
                known.append(one.code)
        return spare

    def _together(self, found: Sequence[Finding], have: Iterable[str]) -> list[Finding]:
        """有慢性腎病時，糖尿病和高血壓要用合併的代碼；高血壓加心衰竭也是（ICD-10-CM 編碼原則：沒寫無關就當成有關）。

        腎病、心衰竭的代碼照樣留著，用來說明第幾期。病人原本已經有的診斷也算在內，但不去改它。
        """
        have = list(have)
        sure = [one for one in found if not one.unsure]
        codes = [*have, *(one.code for one in sure)]
        kidney = next((code for code in codes if code.startswith("N18")), "")
        heart = next((code for code in codes if code.startswith("I50")), "")
        late = kidney in ("N18.5", "N18.6")
        pressure = {(True, True): "I13.2" if late else "I13.0", (True, False): "I12.0" if late else "I12.9", (False, True): "I11.0"}.get((bool(kidney), bool(heart)), "")
        changes = {"I10": pressure, **({"E11.9": "E11.22", "E10.9": "E10.22", "E13.9": "E13.22", "E09.9": "E09.22"} if kidney else {})}
        if any(re.match(r"I1[0-3]", code) for code in have):
            changes["I10"] = ""
            found = [one for one in found if one.code != "I10"]
        because = {one.code: one.text for one in sure}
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
            if family not in kept or kept[family].code.endswith("9") and not one.code.endswith("9"):
                kept[family] = one
        if len([one for one in kept.values() if one.skin]) > 1:
            kept.pop("L29", None)                               # 只是癢，已經有別的皮膚科診斷
        if "L30" in kept and kept["L30"].code == "L30.9" and any(family[:2] == "L2" for family in kept):
            del kept["L30"]                                     # 只寫濕疹，另外已經寫明是哪一種
        return list(kept.values())
