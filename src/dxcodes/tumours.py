"""內臟的腫瘤：原發在哪個器官、哪一葉、哪一側，轉移到哪裡，還在治療或已經沒有復發。

一句話先切成一個一個的詞（器官、部位、左右、「癌」、「轉移」、分期…），再看「癌」旁邊接的是哪個器官；
中間夾了不認得的字就不猜，交回病名表。皮膚的癌（SCC、BCC 沒寫器官的）不在這裡處理。
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from typing import NamedTuple


class Tumour(NamedTuple):
    start: int
    end: int
    codes: tuple[str, ...]      # 空的：這幾個字已經併進別的腫瘤，病名表也不要認
    ask: bool = False           # 有好幾種可能，只列出來
    history: str = ""           # 以前得過的代碼
    treated: bool = False       # 寫了沒有復發、也沒有在治療：現在的和以前的代碼都列，不先勾
    active: bool = False        # 寫了治療中、復發或轉移


#: 器官|寫法|惡性|原位|良性|性質未明|轉移|病史|部位=惡性,原位,良性；…（部位前面的「!」：不必再寫器官）
#: 「#ab」是左右：右 1、左 2，沒寫用 a；兩側有自己的代碼時是 b，沒有（-）就兩側各一個
_ORGANS = r"""
breast|breasts?|mammary|乳房|乳腺|乳(?=癌|管癌|葉癌|原位)|C50.91#9-|D05.9#0-|D24.#9-|D49.3|C79.81|Z85.3|nipple|areola|乳頭|乳暈=C50.01#9-;central|subareolar|retroareolar=C50.11#9-;UIQ|upper[- ]inner(?: quadrant)?|inner[- ]upper(?: quadrant)?|內上(?:象限)?|上內(?:象限)?=C50.21#9-;LIQ|lower[- ]inner(?: quadrant)?|inner[- ]lower(?: quadrant)?|內下(?:象限)?|下內(?:象限)?=C50.31#9-;UOQ|upper[- ]outer(?: quadrant)?|outer[- ]upper(?: quadrant)?|外上(?:象限)?|上外(?:象限)?=C50.41#9-;LOQ|lower[- ]outer(?: quadrant)?|outer[- ]lower(?: quadrant)?|外下(?:象限)?|下外(?:象限)?=C50.51#9-;axillary tail=C50.61#9-;overlapping=C50.81#9-
lung|lung[- ]to[- ]lung|lungs?|pulmonary|bronch(?:us|ial|ogenic)|肺部?|支氣管|C34.9#0-|D02.2#0-|D14.3#0-|D49.1|C78.0#0-|Z85.118|main bronchus|主支氣管=C34.0#0-;!upper lobe|上肺葉?|上葉|lingula=C34.1#0-;!middle lobe|中肺葉?|中葉=C34.2;!lower lobe|下肺葉?|下葉=C34.3#0-
rectosigmoid|recto-?sigmoid(?: junction| colon)*|R-?S(?: colon|[- ]?junction)|直腸乙狀結腸交界處?|C19|D01.1|D12.7|D49.0|C78.5|Z85.048|
rectum|rect(?:um|al)|直腸|C20|D01.2|D12.8|D49.0|C78.5|Z85.048|
anus|anal(?: canal)?|anus|肛門|肛管|C21.0|D01.3|D12.9|D49.0||Z85.048|anal canal|肛管=C21.1
colon|colon(?:ic)?|大腸(?!直腸)|結腸|C18.9|D01.0|D12.6|D49.0|C78.5|Z85.038|!ce?cum|ileo-?cecal valve|IC valve|迴盲瓣|ca?ecal|ca?ecum|盲腸=C18.0,,D12.0;!appendi(?:x|ceal)|闌尾=C18.1,,D12.1;!ascending|A[- ]?colon|升結腸=C18.2,,D12.2;!hepatic flexure|肝曲=C18.3,,D12.3;!transverse|T[- ]?colon|橫結腸=C18.4,,D12.3;!splenic flexure|脾曲=C18.5,,D12.3;!descending|D[- ]?colon|降結腸=C18.6,,D12.4;!sigmoid|S[- ]?colon|乙狀結腸=C18.7,,D12.5
stomach|stomach|gastric|胃部?|C16.9|D00.2|D13.1|D49.0|C78.89|Z85.028|!(?:gastric |gastro-?)?cardia|!?EGJ|GEJ|EC junction|E-?G junction|(?:gastro-?esophageal|esophagogastric) junction|賁門=C16.0;fundus|胃底=C16.1;body|胃體=C16.2;!antr(?:um|al)|胃竇=C16.3;!pylor(?:us|ic)|幽門=C16.4;lesser curvature(?: side)?|LC side|小彎側?=C16.5;greater curvature(?: side)?|GC side|大彎側?=C16.6
esophagus|(?:o)?esophag(?:us|eal)|食道|C15.9|D00.1|D13.0|D49.0|C78.89|Z85.01|upper(?: third| 1/3)?|U/3|cervical|proximal|上段|上三分之一=C15.3;mid(?:dle)?(?: third| 1/3)?|M/3|中段|中三分之一=C15.4;lower(?: third| 1/3)?|L/3|distal|下段|下三分之一=C15.5
pancreas|pancrea(?:s|tic)|胰(?:臟|腺)?|C25.9|D01.7|D13.6|D49.0|C78.89|Z85.07|head|uncinate(?: process)?|頭部?=C25.0;body|體部?=C25.1;tail|尾部?=C25.2;duct(?=\W+(?:ca|cancer)\b)=C25.3;neck=C25.7
bile|(?:common )?bile ducts?|CBD|(?:peri|extra)-?hepatic(?: bile ducts?)?|perihilar|hilar(?= cholangio)|膽管|總膽管|C24.0|D01.5|D13.5|D49.0|C78.89|Z85.09|
ampulla|ampulla(?:ry)?(?: of vater)?|papilla of vater|壺腹部?|C24.1|D01.5|D13.5|D49.0|C78.89|Z85.09|
gallbladder|gall ?bladder|GB|膽囊|C23|D01.5|D13.5|D49.0|C78.89|Z85.09|
liver|liver|hepatic|肝臟?|C22.9|D01.5|D13.4|D49.0|C78.7|Z85.05|
small|small (?:bowel|intestin(?:e|al))|小腸|C17.9|D01.49|D13.39|D49.0|C78.4|Z85.068|!duoden(?:um|al)|十二指腸=C17.0,,D13.2;!jejun(?:um|al)|空腸=C17.1;!ile(?:um|al)|迴腸=C17.2
retro|retroperitoneu?(?:m|al)|後腹腔|C48.0||D20.0|D49.0|C78.6|Z85.89|
peritoneum|(?<!retro)peritone(?:um|al)|omentu?m?(?:al)?|腹膜|C48.2||D20.1|D49.0|C78.6|Z85.89|
nasopharynx|nasopharyn(?:x|geal)|鼻咽|C11.9||D10.6|D49.0|C79.89|Z85.818|
tonsil|tonsil(?:lar|s)?|扁桃腺|C09.9||D10.4|D49.0|C79.89|Z85.818|
uvula|uvula|懸壅垂|C05.2|D00.04|D10.39|D49.0|C79.89|Z85.819|
tonguebase|(?:tongue base|base of (?:the )?tongue|BOT)|舌根部?|C01||D10.1|D49.0|C79.89|Z85.810|
tongue|tongue|舌頭?|C02.9||D10.1|D49.0|C79.89|Z85.810|(?:lateral )?border|lateral|tip|側緣|舌尖|舌緣=C02.1;dorsal|dorsum|舌背=C02.0;ventral|舌腹=C02.2
gum|gum|gingiv(?:a|al)|牙齦|齒齦|C03.9||D10.39|D49.0|C79.89|Z85.818|upper|上=C03.0;lower|下=C03.1
mouthfloor|(?:mouth floor|floor of (?:the )?mouth|FOM)|口底|C04.9||D10.2|D49.0|C79.89|Z85.818|
palate|palat(?:e|al)|顎部?|C05.9||D10.39|D49.0|C79.89|Z85.818|hard|硬=C05.0;soft|軟=C05.1
buccal|bucca(?:l)?(?: mucosa)?|(?:cheek|頰)(?:部)?(?:mucosa|黏膜)|頰黏膜|C06.0||D10.39|D49.0|C79.89|Z85.818|
retromolar|retromolar(?: trigone| area)?|RMT|臼齒後(?:三角)?區?|C06.2||D10.39|D49.0|C79.89|Z85.818|
lip|lips?|唇部?|C00.9|D00.01|D10.0|D49.0|C79.89|Z85.818|upper|上=C00.0;lower|下=C00.1
parotid|parotid(?: gland)?|腮腺|C07||D11.0|D49.0|C79.89|Z85.818|
submandibular|submandibular(?: gland)?|頷下腺|C08.0||D11.7|D49.0|C79.89|Z85.818|
oropharynx|oropharyn(?:x|geal)|口咽|C10.9||D10.5|D49.0|C79.89|Z85.818|
hypopharynx|hypopharyn(?:x|geal)|下咽部?|C13.9||D10.7|D49.0|C79.89|Z85.818|!p[iy]riform(?: sinus)?|梨狀窩=C12
larynx|laryn(?:x|geal)|喉部?|C32.9|D02.0|D14.1|D49.1|C78.39|Z85.21|!supraglott(?:ic|is)|聲門上=C32.1;!subglott(?:ic|is)|聲門下=C32.2;!glott(?:ic|is)|vocal cords?|聲門|聲帶=C32.0
sinus|maxillary(?: sinus)?|上頷竇|C31.0||D14.0|D49.1|C78.39|Z85.22|
nasalcavity|nasal (?:cavity|septum)|鼻腔|鼻中隔|C30.0||D14.0|D49.1|C78.39|Z85.22|
thyroid|thyroid|甲狀腺|C73|D09.3|D34|D49.7|C79.89|Z85.850|
parathyroid|parathyroid|副甲狀腺|C75.0||D35.1|D49.7|C79.89|Z85.858|
adrenal|adrenal(?: gland)?|腎上腺|C74.9#0-||D35.0#0-|D49.7|C79.7#0-|Z85.858|
pituitary|pituitary|腦下垂體|C75.1||D35.2|D49.7|C79.89|Z85.858|
thymus|thym(?:us|ic)|胸腺|C37||D15.0|D49.89|C79.89|Z85.238|
mediastinum|mediastin(?:um|al)|縱[膈隔]腔?|C38.3||D15.2|D49.89|C78.1||
pleura|pleura(?:l)?|肋膜|胸膜|C38.4||D19.0|D49.1|C78.2||
kidney|kidneys?|renal(?: cell)?|腎臟?|C64.#9-|D09.19|D30.0#0-|D49.51#9-|C79.0#0-|Z85.528|
renalpelvis|renal pelvis|腎盂|C65.#9-|D09.19|D30.1#0-|D49.59|C79.0#0-|Z85.53|
ureter|ureter(?:al)?|輸尿管|C66.#9-|D09.19|D30.2#0-|D49.59|C79.19|Z85.54|
bladder|(?:urinary )?(?<!gall )(?<!gall)bladder|UB|膀胱|C67.9|D09.0|D30.3|D49.4|C79.11|Z85.51|trigone=C67.0;dome=C67.1;lateral wall=C67.2;anterior wall=C67.3;posterior wall=C67.4;bladder neck=C67.5
prostate|prostat(?:e|ic)|攝護腺|前列腺|C61|D07.5|D29.1|D49.59|C79.82|Z85.46|
testis|testic(?:le|ular)|testis|睪丸|C62.9#0-||D29.2#0-|D49.59|C79.82|Z85.47|
endometrium|endometri(?:um|al)|子宮內膜|C54.1|D07.0|D26.1|D49.59|C79.82|Z85.42|
cervix|cervi(?:x|cal)(?!\s*(?:spine|disc|LN|lymph|esoph|spondyl|radicul))|子宮頸|C53.9|D06.9|D26.0|D49.59|C79.82|Z85.41|
uterus|uter(?:us|ine)|子宮(?!頸|內膜)|C55||D26.9|D49.59|C79.82|Z85.42|
ovary|ovar(?:y|ies|ian)|卵巢|C56.#93|D07.39|D27.9|D49.59|C79.6#03|Z85.43|
tube|fallopian(?: tube)?|輸卵管|C57.0#0-|D07.39|D28.2|D49.59|C79.82|Z85.44|
brain|brain|cerebr(?:um|al)|腦部?|C71.9||D33.2|D49.6|C79.31|Z85.841|frontal(?: lobe)?|額葉=C71.1;temporal(?: lobe)?|顳葉=C71.2;parietal(?: lobe)?|頂葉=C71.3;occipital(?: lobe)?|枕葉=C71.4;!cerebell(?:um|ar)|小腦=C71.6;brain ?stem|pons|pontine|腦幹=C71.7
meninges|(?:lepto)?mening(?:es|eal)|腦膜|C70.9||D32.9|D49.7|C79.32|Z85.848|
marrow|(?:bone )?marrow|骨髓|||||C79.52||
bone|bones?|bony|skeletal|spin(?:e|al)|vertebra[el]?|ribs?|pelvic bone|骨頭?|脊椎|肋骨|C41.9||D16.9|D49.2|C79.51|Z85.830|(?:(?:distal|proximal) )?(?:femur|femoral|tibia|fibula)|股骨|脛骨=C40.2#0-;(?:(?:distal|proximal) )?(?:humerus|humeral|radius|ulna)|scapula|肱骨=C40.0#0-;mandible|下顎骨=C41.1;skull|顱骨=C41.0;sacrum|ilium|骨盆=C41.4;ribs?|sternum|肋骨=C41.3;spine|vertebrae?|脊椎=C41.2
skinmet|skin|cutaneous|subcutaneous|皮膚|皮下|||||C79.2||
spleen|splen(?:ic|ium)|spleen|脾臟?|C26.1||D13.9|D49.0|C78.89||
softtissue|muscles?|soft tissue|肌肉|||||C79.89||
"""
#: 淋巴結在哪裡
_NODES = (("C77.0", r"neck|cervical|supraclav\w*|SCF|SCN|submandibular|submental|jugular|level [IV]+[ab]?|頸部?|鎖骨上"), ("C77.1", r"mediastin(?:al|um)|hilar|(?:intra)?thoracic|(?:para)?tracheal|subcarinal|縱[膈隔]腔?|肺門"),
          ("C77.2", r"(?:intra-?)?abdom(?:en|inal)|mesenteric|(?:para-?)?aortic|PALN|retroperitoneal|perigastric|celiac|portal|腹腔內?|腹部"), ("C77.3", r"axill(?:a|ary)|腋下|腋窩?"),
          ("C77.4", r"inguinal|groin|鼠[蹊蹼]部?|腹股溝"), ("C77.5", r"pelvi(?:c|s)|iliac|obturator|骨盆腔?"))

#: 病名本身就說了器官的：寫法|器官|代碼（空的：照器官）|惡性 m、原位 s、性質未明 u
_NAMED = r"""
cholangio-?(?:carcinoma|ca)\W{1,3}(?:peri-?)?hilar|bile|C24.0|m
HCC|hepatocellular (?:carcinoma|ca|cancer)|hepatoma|肝細胞癌|liver|C22.0|m
cholangiocarcinoma|cholangio-?ca|膽管細胞癌|bile|C22.1|m
intra-?hepatic (?:cholangiocarcinoma|bile duct (?:ca|cancer|carcinoma))|肝內膽管癌|bile|C22.1|m
膽管癌|bile duct (?:ca|cancer|carcinoma)|bile|C22.1+C24.0|q
Klatskin'?s?(?: tumou?r)?|bile|C24.0|m
RCC|renal cell (?:carcinoma|ca|cancer)|腎細胞癌|kidney||m
UTUC|upper (?:urinary )?tract (?:urothelial carcinoma|UC)|上泌尿道上皮癌|renalpelvis|C65.#9-+C66.#9-|q
NPC|nasopharyngeal (?:carcinoma|ca|cancer)|nasopharynx||m
NSCLC|SCLC|(?:non-?)?small cell lung (?:cancer|ca|carcinoma)|小細胞肺癌|非小細胞肺癌|lung||m
IDC|ILC|TNBC|(?:invasive|infiltrating) (?:ductal|lobular) (?:carcinoma|ca)|triple[- ]negative breast (?:cancer|ca)|侵襲性(?:乳管|乳葉|小葉)癌|breast||m
(?<!extramammary )(?:mammary )?Paget'?s?(?: disease)?(?=[^;]{0,25}(?:nipple|breast|乳))|breast|C50.01#9-|m
mCRPC|CRPC|castration[- ]resistant prostate (?:cancer|ca)|去勢抗性攝護腺癌|prostate||m
DCIS|ductal carcinoma in[- ]situ|乳?管原位癌|breast|D05.1#0-|s
LCIS|lobular carcinoma in[- ]situ|乳?小?葉原位癌|breast|D05.0#0-|s
breast FAs?|breast|D24.#9-|b
fibro-?adenomas?|乳?房?纖維腺瘤|intra-?ductal papillomas?|breast|D24.#9-|b
(?:breast|mammary) papillomas?|乳房?(?:管內)?乳突瘤|breast|D24.#9-|b
phyllodes? tumou?r|(?:cysto)?sarcoma phyllodes|葉狀(?:腫)?瘤|breast|D48.6#0-|u
GBM|glioblastoma(?: multiforme)?|(?:anaplastic )?astrocytoma|(?:high[- ]grade )?glioma|膠質母細胞瘤|brain||m
osteosarcoma|Ewing'?s? sarcoma|骨肉瘤|bone||m
follicular neoplasm|thyroid|D44.0|u
thymomas?|胸腺瘤|thymus|C37+D15.0|q
"""
_NEURO = {"stomach": "092", "lung": "090", "rectum": "026", "colon": "029", "small": "019", "kidney": "093", "thymus": "091", "C17.0": "010", "C17.1": "011", "C17.2": "012", "C18.0": "021", "C18.1": "020",
          "C18.2": "022", "C18.4": "023", "C18.6": "024", "C18.7": "025"}
_GIST = {"esophagus": "1", "stomach": "2", "small": "3", "colon": "4", "rectum": "5"}
#: 良性腺瘤有自己代碼、可以直接照部位勾的器官
_ADENOMA = frozenset("colon rectum rectosigmoid stomach small parathyroid pituitary adrenal thyroid liver parotid submandibular ampulla kidney".split())
_SARCOMA = frozenset(("retro", "breast", "uterus"))
_UROTHELIAL = frozenset(("bladder", "ureter", "renalpelvis"))
#: 「metastatic liver cancer」說的是轉移到那裡
_SPREAD_TO = frozenset(("liver", "bone", "brain", "peritoneum", "pleura", "marrow", "meninges"))


class _Part(NamedTuple):
    pattern: re.Pattern[str]
    codes: tuple[str, ...]


class _Organ(NamedTuple):
    key: str
    malignant: str
    in_situ: str
    benign: str
    unclear: str
    spread: str
    history: str
    parts: tuple[_Part, ...]


def _word(pattern: str) -> str:
    """英文前後不能再接字母，中文不必。"""
    return rf"(?:(?<![A-Za-z])(?:{pattern})(?![A-Za-z])|(?<=[A-Za-z])(?![A-Za-z])(?:{pattern}))"


def _organs() -> tuple[dict[str, _Organ], list[tuple[str, str]], list[str], list[str]]:
    organs: dict[str, _Organ] = {}
    sites: list[tuple[str, str]] = []
    parts: list[str] = []
    alone: list[str] = []
    for line in _ORGANS.strip().splitlines():
        head, _bar, tail = line.partition("|")
        # 寫法和部位裡也有「|」：從第一個代碼的地方切開
        cut = re.search(r"\|(?=(?:[CD]\d[\dA]?[.\d#-]*)?\|(?:D\d|\|))", tail)
        assert cut, line
        fields = tail[cut.end():].split("|", 6)
        kinds = []
        for each in filter(None, fields[6].split(";")):
            said, codes = each.rsplit("=", 1)
            (alone if said[0] == "!" else parts).append(said.replace("!?", "").lstrip("!"))
            kinds.append(_Part(re.compile(said.replace("!?", "").lstrip("!"), re.I), tuple([*codes.split(","), "", ""][:3])))
        organs[head] = _Organ(head, fields[0], fields[1], fields[2], fields[3], fields[4], fields[5], tuple(kinds))
        sites.append((head, tail[:cut.start()]))
    return organs, sites, parts, alone


ORGANS, _SITES, _PARTS, _ALONE = _organs()
_NAMED_ROWS = [(said, organ, code, kind) for said, organ, code, kind in (line.rsplit("|", 3) for line in _NAMED.strip().splitlines())]
_ANY_CANCER = (r"SCC|SqCC|squamous(?: cell)? (?:carcinoma|ca|cancer)|adeno-?(?:carcinomas?|ca)|(?:micro-?)?carcinomas?|cancers?|ca(?!\s*-?\s*\d)(?!\s*[:=])|malignan(?:cy|t (?:tumou?r|neoplasm))|(?:腺|鱗狀細胞|鱗狀|鱗|小細胞|管狀)?癌(?!前)症?|惡性腫瘤")
_IN_SITU = r"(?:adeno-?)?carcinoma in[- ]situ|CIS|SCC in[- ]situ|原位癌"
_TOKENS = re.compile("|".join((
    rf"(?P<other_name>大腸直腸癌?|{_word('colorectal(?: cancer| ca)?')})",             # 沒說是結腸還是直腸：病名表會列出來問
    rf"(?P<situ>{_word(_IN_SITU)})",
    rf"(?P<gone>{_word('intra-?hepatic (?:metasta(?:sis|ses)|mets?)|肝內轉移')})",
    *(rf"(?P<n{n}>{_word(said)})" for n, (said, _organ, _code, _kind) in enumerate(_NAMED_ROWS)),
    rf"(?P<gist>{_word('GISTs?|gastrointestinal stromal tumou?rs?|胃腸道?基質瘤')})", rf"(?P<neuro>{_word('NETs?|neuroendocrine tumou?rs?|carcinoid(?: tumou?rs?)?|神經內分泌(?:腫)?瘤')})",
    rf"(?P<unknown>{_word('(?:cancer of |carcinoma of )?(?:unknown|occult) primary(?: site| origin| cancer)?|primary unknown|(?-i:CUP)|原發(?:部位)?不明(?:癌)?')})",
    r"(?P<lobe>(?<![A-Za-z])[RL][UML]L(?![A-Za-z]))",
    rf"(?P<nodes>{_word('L ?/?N ?s?|LAPs?|lymph ?nodes?|lymphatic|nodal|nodes|淋巴腺?結?')}(?:\s*\(\+\))?)",
    rf"(?P<spread>{_word('metasta(?:sis|ses|tic|sized)|mets?|meta|seeding|carcinomatosis|secondary (?:and unspecified )?malignant neoplasm')}|[續繼]發性?惡性腫瘤|(?:多處|多發性?|遠端)?轉移)",
    rf"(?P<hn>{_word('head (?:and|&) neck|H&N')}|頭頸部?)",
    rf"(?P<alone>{_word('|'.join(_ALONE))})",
    *(rf"(?P<s_{key}>{_word(said)})" for key, said in sorted(_SITES, key=lambda one: one[0] not in ("renalpelvis", "tonguebase", "parathyroid", "retro", "nasopharynx", "marrow"))),
    *(rf"(?P<l{n}>{_word(said)})" for n, (_code, said) in enumerate(_NODES)),
    rf"(?P<part>{_word('|'.join(sorted(_PARTS, key=lambda said: not re.search('femur|humerus|wall', said))))})",
    r"(?P<both>(?<![A-Za-z])(?:bilateral(?:ly)?|bil\.?|both)(?![A-Za-z])|雙側?|兩側)", r"(?P<other_side>(?<![A-Za-z])contralateral(?![A-Za-z])|對側)", r"(?P<same_side>(?<![A-Za-z])ipsilateral(?![A-Za-z])|同側)",
    r"(?P<right>(?<![A-Za-z])(?:(?i:right|rt\.?)|R(?:'?t)?)(?![A-Za-z/])|右側?)", r"(?P<left>(?<![A-Za-z])(?:(?i:left|lt\.?)|L(?:'?t)?)(?![A-Za-z/\d])|左側?)",
    rf"(?P<sarcoma>{_word('(?:lipo|leiomyo|soft tissue |carcino)?sarcomas?')}|肉瘤)", rf"(?P<urothelial>{_word('UC|TCC|(?:urothelial|transitional)(?: cell)? (?:carcinoma|ca|cancer)|泌尿上皮癌')})",
    rf"(?P<cancer>{_word(_ANY_CANCER)})",
    rf"(?P<adenoma>{_word('(?:tubul(?:ar|o-?villous) |villous |adenomatous |sessile serrated |serrated |pleomorphic |follicular )*adenomas?|adenomatous polyps?|warthin(?:.s)? tumou?rs?')}|(?:管狀|絨毛狀?)*腺瘤)",
    rf"(?P<tumor>{_word('tumou?rs?|neoplasms?')}|腫瘤)",
    r"(?P<and>(?<![A-Za-z])(?i:and)(?![A-Za-z])|[&+/、]|[和及與])", r"(?P<comma>[,，:：()（）\[\]-])", r"(?P<to>(?<![A-Za-z])(?i:to)(?![A-Za-z])|至|到)", r"(?P<from>(?<![A-Za-z])(?i:from)(?![A-Za-z])|來自)",
    r"(?P<fill>(?<![A-Za-z])(?:(?i:of|in|at|over|the|on(?= (?:the )?(?:right|left))|advanced|early|locally|extensive|limited|disease|recurrent|primary|invasive|infiltrating|differentiated|(?:moderate|poor|well)(?:ly)?|papillary|follicular|medullary|anaplastic|clear|cell|squamous|ductal|"
    r"lobular|serous|mucinous|high|low|grade|gr\.?|stage|triple|negative|positive|small|non|type|male|female|synchronous|double|multiple|multi|distant|new|site|area|region|cancer|status|foci|pTNM|(?:endometri|muc)(?:oid|inous)|carcinomatous|inflammatory|metaplastic|tubular|apocrine|(?:un|border-?line )?resectable|inoperable|operable|bulky|occult|intestinal|diffuse|signet|ring|LS|ES|LD|ED|variant|histology)(?![A-Za-z])|"
    r"[cypr]{0,3}T(?:is|\d)[A-Za-z\d]*|[cp]?N\d[a-z]?(?:M\d[a-z]?)?|M\d[a-z]?|[IV]{1,4}[ABC]?\d?|(?:ER|PR|HER-?2|Her-?2|EGFR|ALK|KRAS|PD-?L1|p16|Ki-?67|L858R|MSI-?H|S\d(?:/\d)?|EC-?T)(?![A-Za-z]))|\d+(?:\.\d+)?\s*(?:[x*×]\s*\d+(?:\.\d+)?\s*)?(?:cm|mm|%)?(?![A-Za-z\d])"
    r"|\([+\-]+\)|[+\-.%#]|第?[一二三四]+期|末期|晚期|早期|的|部位?|復發性?|處|多處|多發性?|新)",
    r"(?P<space>\s+)", r"(?P<other>[A-Za-z][A-Za-z'\d]*|.)")), re.I | re.S)


class _Token(NamedTuple):
    kind: str
    value: str
    start: int
    end: int
    text: str


#: 還在治療、復發：現在的癌症
_ACTIVE = re.compile(r"\b(?:recur\w*|relaps\w*|progress(?:ed|ion|ive)|PD|refractory|residual|unresectable|inoperable|metasta\w*|mets?|palliative|salvage|hospice|(?:neo-?)?adj(?:uvant|\.)?|maintenance|"
                     r"(?:under|undergoing|during|ongoing|current(?:ly)?|now|continue|keep|for|start(?:ed)?|on)\s+(?:[A-Za-z-]+\s+)?(?:C/T|(?-i:R/?T)|CCRT|chemo\w*|radio\w*|treatment|therapy|target\w*|immuno\w*|hormon\w*|ADT|TKI|AI)|CCRT|"
                     r"tamoxifen|letrozole|anastrozole|exemestane|fulvestrant|herceptin|enhertu|kadcyla|keytruda|opdivo|xeloda|capecitabine|UFUR|TS-?1|S-1|leuprolide|enzalutamide|abiraterone|temozolomide|TMZ|"
                     r"FOLFOX|FOLFIRI|GEMOX|R-?CHOP|gemcitabine|\w{3,}(?:tinib|nib|mab|taxel|platin|ciclib|parib))\b|化療中|放療中|治療中|標靶|免疫治療|荷爾蒙治療|復發|轉移|輔助|惡化|緩和|安寧|(?:PSA|CEA|AFP)\s*(?:rising|elevat\w*|↑|上升)", re.I)
#: 沒有復發、沒有腫瘤了
_OVER = re.compile(r"\b(?:NED|(?:no|without)\s+(?:(?:evidence|sign)s? of\s+|definite\s+|local\s+|obvious\s+)*(?:disease|recur\w*|tumou?r|BCR|biochemical (?:recurrence|failure)|residual\w*(?: tumou?r| disease)?|relapse)|(?:disease|tumou?r|cancer|recurrence)[- ]free|in (?:complete )?remission|CR(?: now)?|(?:complete|excellent|biochemical) (?:remission|response)|cured)\b"
                   r"|(?:無|未|沒有?|未見|無明顯)(?:再)?(?:復發|腫瘤|殘存)(?:跡象|轉移)?|已?(?:治癒|痊癒)|完全緩解", re.I)
_SURGERY = r"(?:MRM|BCS|mastectomy|SM|TM|NSM|SSM|lumpectomy|lobectomy|nephrectomy|RN|PN|RNU|oophorectomy|adrenalectomy|segmentectomy|wedge|op(?:eration)?|excision|resection|手術|切除)"
_SIDE_OF_SURGERY = re.compile(rf"(?<![A-Za-z])(?:(?i:(right|rt\.?|r't)|(left|lt\.?|l't))|(R)|(L)|(右)|(左))(?:側|\s)*(?:(?i:partial|radical|total|simple|robotic|lap\w*|modified)\s+)*(?i:{_SURGERY})(?![A-Za-z])"
                              rf"|(?<![A-Za-z])(?i:{_SURGERY})\s*[,，(（]?\s*(?:(?i:(right|rt\.?|r't)|(left|lt\.?|l't))|(R)|(L)|(右)|(左))(?:側)?(?=\s*(?:[,，)）;]|\d|$))")
_LOBE_TAKEN = re.compile(r"\b([RL][UML]L)\s+(?:lobectomy|segmentectomy|wedge)|\b(?:lobectomy|segmentectomy|wedge(?: resection)?)\s*(?:of|,|\()?\s*([RL][UML]L)\b", re.I)
_SIDE_ALONE = re.compile(r"(?:^|[,，(（]|癌)\s*(?:(?i:(right|rt\.?|r't)|(left|lt\.?|l't))|(R)|(L)|(右)|(左))側?(?:\s*(?=[,，)）]|$)|(?<=側)\s)")      # 「with pleural metastasis, left, …」
_NOT_TREATING = re.compile(r"\bs/p\b[^,，;；。\n]{0,20}(?:\+|and|&)\s*adj\w*\.?\s+(?:tx|therapy|treatment)|(?:\bs/p\s+)?(?:neo-?)?adj\w*\.?\s+[^,，;；。\n]{0,40}\b(?:completed?|finished|done)\b(?:\s*(?:on |in |at )?\d[\d/.-]*)?|\b(?:off|finished|completed|s/p|after|post|refused?)\s*(?:adj\w*\.?\s+|palliative\s+)?(?:C/T|(?-i:R/?T)|CCRT|chemo\w*|radio\w*)(?:\s*(?:[+&,/]|and)\s*(?:C/T|(?-i:R/?T)|CCRT|chemo\w*|radio\w*))*", re.I)


_NO_SPREAD = re.compile(r"\b(?:no|without|negative for|deny|denied)\b[^,，;；。]{0,40}?metasta\w*|(?:無|未|沒有?)[^,，;；。]{0,8}轉移|(?:metasta\w*|mets?)\s+(?:was |were |s/p )?(?:resect\w*|remov\w*|ablat\w*|metastasectomy)", re.I)
_AFTER_ITS_SURGERY = (re.compile(r"\b(?:after|post|following|since)[\s-]+(?:(?:right|left|rt|lt|R|L)\.?\s+)?$", re.I), re.compile(r"\s*(?:surgery|op\b|operation|resection|(?-i:R/?T)\b|radio\w*|treatment|C/T\b|chemo\w*)", re.I))


def is_over(text: str) -> bool:
    """寫了沒有復發，而且沒有寫還在治療。"""
    return bool(_OVER.search(text)) and not is_active(text)


def is_active(text: str) -> bool:
    return bool(_ACTIVE.search(_NOT_TREATING.sub(" ", _OVER.sub(" ", _NO_SPREAD.sub(" ", text)))))


#: 「SCC, lung exam normal」：說的是檢查，不是癌在哪裡
_EXAMINED = re.compile(r"\s*(?:(?:physical )?exam(?:ination)?|sounds?|function|auscultation|:?\s*(?:is |was |are )?(?:clear|normal|unremarkable|WNL|negative))\b|\s*(?:功能|聽診|檢查)?正常", re.I)


def _split(clause: str) -> list[_Token]:
    tokens = []
    for m in _TOKENS.finditer(clause):
        kind = m.lastgroup or ""
        if kind == "space" or kind[:2] == "s_" and _EXAMINED.match(clause, m.end()):
            continue
        value = ""
        if kind[:2] == "s_":
            kind, value = "site", kind[2:]
        elif kind == "lobe":                                        # 「RUL」：右、上葉
            tokens.append(_Token("side", m[0][0].upper(), m.start(), m.start() + 1, ""))
            kind, value = "part", {"U": "upper lobe", "M": "middle lobe", "L": "lower lobe"}[m[0][1].upper()]
        elif kind in ("right", "left", "both", "other_side", "same_side"):
            kind, value = "side", {"right": "R", "left": "L", "both": "B", "other_side": "O", "same_side": "S"}[kind]
        elif kind == "alone":
            kind, value = "part", m[0]
        elif kind == "part":
            value = m[0]
        elif re.fullmatch(r"n\d+", kind):
            _said, organ, code, mark = _NAMED_ROWS[int(kind[1:])]
            kind, value = "head", f"{mark} {organ} {code}"
            if "+C66" in code and re.search("renal pelvis|ureter|腎盂|輸尿管", clause, re.I):       # 寫了是哪一段
                value = "urothelial  "
            if organ == "breast" and mark == "u" and (sort := re.search(r"\b(?:benign|malignant)\b|良性|惡性", clause, re.I)):      # 官方索引：phyllodes, benign → D24、malignant → C50
                value = "b breast D24.#9-" if sort[0].lower() in ("benign", "良性") else "m breast "
        elif kind in ("cancer", "situ", "adenoma", "tumor", "gist", "neuro", "sarcoma", "urothelial"):
            kind, value = "head", {"cancer": "m", "situ": "s", "adenoma": "b", "tumor": "t"}.get(kind, kind) + "  "
        elif re.fullmatch(r"l\d+", kind):
            kind, value = "region", _NODES[int(kind[1:])][0]
        elif kind == "hn":
            kind = "fill"
        if tokens and tokens[-1].kind == "nodes" and re.match("recur|復發", m[0], re.I):         # 「NPC, neck LN recurrence」
            tokens[-1] = tokens[-1]._replace(end=m.end(), text=tokens[-1].text + " (+)")
            continue
        tokens.append(_Token(kind, value, m.start(), m.end(), m[0]))
    return tokens


def _whole(one: _Token) -> str:
    """不必再寫器官的部位（cecal、RUL、glottic）是哪一個器官的。"""
    return next((organ.key for organ in ORGANS.values() for part in organ.parts if part.pattern.fullmatch(one.value)), "") if one.kind == "part" and _IS_ALONE.fullmatch(one.value) else ""


_IS_ALONE = re.compile("|".join(_ALONE), re.I)


def _sided(code: str, side: str) -> tuple[str, ...]:
    """「C34.1#0-」→ 右 C34.11、左 C34.12、沒寫 C34.10；兩側就各一個。"""
    if "#" not in code:
        return (code,) if code else ()
    before, digits = code.split("#")
    if side == "B":
        return (before + digits[1],) if digits[1] != "-" else (before + "1", before + "2")
    return (before + {"R": "1", "L": "2"}.get(side, digits[0]),)


class _Primary(NamedTuple):
    organ: str
    kind: str                   # m 惡性、s 原位、b 良性、u 性質未定、t 只說是腫瘤
    side: str
    codes: tuple[str, ...]      # 還沒填左右的代碼
    exact: bool                 # 寫了是哪一部位
    ask: bool
    start: int
    end: int


def _spreads(tokens: list[_Token], used: set[int], side_of_primary: str) -> list[tuple[int, int, tuple[str, ...]]]:
    """每一個「轉移」和它前後列的器官。"""
    found = []
    for n, one in enumerate(tokens):
        if one.kind == "nodes" and one.text.rstrip().endswith("(+)") and any(each.kind == "head" for each in tokens[:n]):
            one = one._replace(kind="spread")                       # 「neck LN(+)」「neck LN recurrence」
            last = n
        elif one.kind != "spread":
            continue
        else:
            last = n - 1
        first, seen = n, False
        for m in range(last, -1, -1):
            each = tokens[m]
            if m in used or each.kind not in ("site", "region", "nodes", "side", "fill", "and", "comma", "part") or each.kind == "fill" and each.text.lower() not in _LISTING or each.kind == "part" and not _whole(each) and not _BONES.fullmatch(each.value):
                break
            if each.kind == "comma" and (each.text not in ",，" or not m or tokens[m - 1].kind not in ("site", "region", "nodes")):
                break
            if each.kind in ("site", "region", "nodes", "part"):
                first, seen = m, True
            elif each.kind == "side" and seen and first == m + 1:
                first = m
        end = n
        if seen and all(tokens[k].kind in ("nodes", "side", "fill", "and") for k in range(first, n)):      # 「LN metastasis, left supraclavicular」
            m = next((k for k in range(n + 1, min(n + 4, len(tokens))) if tokens[k].kind not in ("comma", "side", "fill")), 0)
            if m and tokens[m].kind == "region":
                end = m
        if not seen:
            m = n + 1
            adjective = re.match(r"metastatic", one.text, re.I)
            if adjective:                                           # 「metastatic breast cancer, right, to lung, liver」
                near = next((k for k in range(m, len(tokens)) if tokens[k].kind not in ("fill", "side")), len(tokens))
                if near < len(tokens) and not (tokens[near].kind == "site" and tokens[near].value in _SPREAD_TO or tokens[near].kind in ("nodes", "region")):
                    m = next((k + 1 for k in range(near, len(tokens)) if tokens[k].kind == "to"), len(tokens))
                    if tokens[near].kind == "head" and tokens[near].value[2:3] == " " and m == len(tokens):       # 「metastatic adenocarcinoma in liver」
                        m = near + 1
            start = m
            while m < len(tokens) and (tokens[m].kind in ("site", "region", "nodes", "side", "and", "comma", "to") or tokens[m].kind == "fill" and tokens[m].text.lower() in _LISTING):
                if tokens[m].kind in ("site", "region", "nodes"):
                    if not seen:
                        first = start
                    seen, end = True, m
                m += 1
            if seen and adjective and end + 1 < len(tokens) and tokens[end + 1].kind == "head":
                if tokens[first].kind == "site" and tokens[end].value not in _SPREAD_TO:
                    continue
                end += 1                                            # 「metastatic liver cancer」
        if not seen:
            continue
        span = range(first, max(n, end) + 1) if first <= n else [n, *range(first, end + 1)]
        listed, side = [], ""
        nodes = any(tokens[k].kind == "nodes" for k in span)
        regions = [tokens[k] for k in span if tokens[k].kind == "region"]
        for k in span:
            each = tokens[k]
            if each.kind == "side":
                side = {"O": {"R": "L", "L": "R"}.get(side_of_primary, ""), "S": side_of_primary}.get(each.value, each.value)
                continue
            organ = each.value if each.kind == "site" else _whole(each)
            if organ and nodes and organ == "cervix":
                listed.append("C77.0")
            elif organ and nodes and organ in ("mediastinum", "retro", "submandibular") and k + 1 < len(tokens) and tokens[k + 1].kind in ("nodes", "region", "and"):
                listed.append({"mediastinum": "C77.1", "retro": "C77.2"}.get(organ, "C77.0"))
            elif organ:
                listed += _sided(ORGANS[organ].spread, side)
                side = ""
            elif each.kind == "region":
                listed.append(each.value)
            elif each.kind == "nodes" and not regions and not any(code[:3] == "C77" for code in listed):
                listed.append("C77.9")
        found.append((min(tokens[k].start for k in span), max(tokens[k].end for k in span) if first <= n else tokens[n].end, tuple(dict.fromkeys(filter(None, listed)))))
        if first > n:
            found.append((tokens[first].start, tokens[end].end, ()))
        used.update(span)
    return found


_LISTING = frozenset("multiple multi distant new the of in at over 的 多處 多發 多發性 處 部 新 部位 region area bone".split())
_BONES = re.compile(r"(?:(?:distal|proximal) )?(?:femur|humerus)|sacrum|ilium|skull|sternum|scapula|股骨|肱骨|顱骨", re.I)


def _primaries(tokens: list[_Token], used: set[int], clause: str) -> list[_Primary]:
    """每一個「癌」和它前後寫的器官、部位、左右。"""
    found: list[_Primary] = []
    for n, head in enumerate(tokens):
        if head.kind != "head" or n in used:
            continue
        kind, implied, code = head.value.split(" ")
        keys: list[str] = [implied] if implied else []
        mine = {n}
        allowed = ("site", "part", "side", "fill", "comma", "and")
        for m in range(n - 1, -1, -1):                              # 往前找
            one = tokens[m]
            if m in used or one.kind not in allowed:
                break
            key = one.value if one.kind == "site" else _whole(one)
            if key and keys and key not in keys:
                if tokens[m + 1].kind != "and" or implied:
                    break
            if one.kind == "comma" and keys and not (m and tokens[m - 1].kind in ("site", "part", "side") and m - 1 not in used and (tokens[m - 1].value in keys or tokens[m - 1].kind != "site")):
                break
            if key and key not in keys:
                keys.append(key)
            mine.add(m)
        for m in range(n + 1, len(tokens)):                         # 往後找：前面已經有器官的，只看同一個器官的部位和左右
            one = tokens[m]
            same = one.kind == "head" and (one.value.split(" ")[1] in ("", *keys)) and one.value[0] == kind and m not in used
            if m in used or one.kind not in allowed and not same:
                break
            if one.kind in ("and", "comma") and _next_one(tokens, m + 1) or one.kind == "side" and _ANOTHER_LUMP.match(clause, one.end):
                break
            key = one.value if one.kind == "site" else _whole(one)
            if key and keys and key not in keys and not (tokens[m - 1].kind in ("and", "comma") and tokens[m - 1].text not in ",，:：()（）" and not implied and not any(tokens[k].kind == "head" for k in range(m, min(m + 3, len(tokens))))):
                break
            if one.kind == "side" and m + 1 < len(tokens) and (tokens[m + 1].kind in ("head", "region", "nodes", "other", "spread") and tokens[m + 1].text.lower() not in _AFTER_SIDE and not ("側" in one.text and tokens[m + 1].start > one.end) and not re.match(r"[;；。]", tokens[m + 1].text)
                                                               or tokens[m + 1].kind == "site" and keys and tokens[m + 1].value not in keys and not ("側" in one.text and tokens[m + 1].start > one.end)):
                break
            if key and key not in keys:
                keys.append(key)
            mine.add(m)
        if not keys and kind == "m" and _RESULT.search(clause[max(head.start - 30, 0):head.start]) and len(sites := {one.value for one in tokens[:n] if one.kind == "site"}) == 1:
            keys = [key for key in sites if key not in _SPREAD_TO and ORGANS[key].malignant]        # 「thyroid nodule, FNA: papillary carcinoma」
            mine |= {m for m in range(n) if tokens[m].kind in ("side", "site", "part") and m not in used}
        if not keys:
            continue
        for key in keys:
            found += _of_one(key, kind, code, [tokens[m] for m in sorted(mine)], n if len(keys) == 1 else -1, head, len(keys) > 1)
        used.update(m for m in mine if tokens[m].kind in ("site", "part", "side", "head"))
    return found


_ANOTHER_LUMP = re.compile(r"\s*(?:breast|thyroid|lung|kidney|renal|乳房?|甲狀腺|肺)?\s*(?:mass|nodul|lump|lesion|cyst|pain|calcif|硬塊|腫塊|結節|囊腫)", re.I)       # 「Rt breast IDC, Lt breast mass」
_RESULT = re.compile(r"(?:FNA|\bpath\w*|biops\w*|\bbx\b|CNB|切片|病理)\s*(?:report|result|報告)?\s*[:：=]?\s*(?:(?:papillary|follicular|medullary|invasive|c/w|consistent with|showed|shows|proved|proven)\s+)*$", re.I)


def _next_one(tokens: list[_Token], m: int) -> bool:
    """「Rt breast IDC and Lt breast LCIS」：接下來寫的是另一側的另一個腫瘤。"""
    side = False
    while m < len(tokens) and tokens[m].kind in ("side", "site", "part", "fill"):
        side = side or tokens[m].kind == "side"
        m += 1
    return side and m < len(tokens) and tokens[m].kind == "head"


_AFTER_SIDE = frozenset(("s", "on", "under", "with", "w", "stage", "for", "plan", "post", "arrange", "ypt", "併", "合", "術", "已", "目"))


def _of_one(key: str, kind: str, code: str, mine: list[_Token], _n: int, head: _Token, several: bool) -> list[_Primary]:
    """同一個器官寫的部位和左右；「R UOQ, L LIQ」是兩顆。"""
    organ = ORGANS[key]
    if kind == "sarcoma" and key not in _SARCOMA or kind == "urothelial" and key not in _UROTHELIAL or kind == "b" and not code and key not in _ADENOMA:
        return []
    units: list[tuple[str, list[_Part]]] = [("", [])]
    for one in mine:
        if one.kind == "side" and one.value in "RLB" and "#" in organ.malignant + organ.benign + code + "".join(each for part in organ.parts for each in part.codes):
            side, parts = units[-1]
            if not side or side == one.value:
                units[-1] = (one.value, parts)
            else:
                units.append((one.value, []))
        elif one.kind in ("part", "site") and (part := next((part for part in organ.parts if part.pattern.fullmatch(one.value if one.kind == "part" else one.text)), None)) and part not in units[-1][1]:
            units[-1][1].append(part)
    sides = {side for side, _parts in units}
    if {"R", "L"} <= sides:
        units = [(side, parts) for side, parts in units if side in ("R", "L")]
    spots = [one for one in mine if one.kind in ("site", "part", "head")]
    start, end = min(one.start for one in spots), max(one.end for one in spots)
    if several:
        spot = [one for one in mine if one.kind == "site" and one.value == key or one.kind == "part" and _whole(one) == key]
        start, end = (spot[0].start, spot[-1].end) if spot else (start, end)
    found = []
    for side, parts in units:
        which = {"m": 0, "s": 1, "b": 2}.get(kind[0] if kind in ("m", "s", "b") else "m", 0)
        templates = [part.codes[which] or part.codes[0] if which == 0 else part.codes[which] for part in parts]
        whole = (organ.malignant, organ.in_situ, organ.benign)[which]
        ask = kind == "t"
        if kind == "gist":
            templates = [f"C49.A{_GIST.get(key, '9')}"]
        elif kind == "neuro":
            tail = next((_NEURO[part.codes[0]] for part in parts if part.codes[0] in _NEURO), _NEURO.get(key, ""))
            templates, ask = ([f"C7A.{tail}", f"D3A.{tail}"] if tail else ["C7A.8", "D3A.8"]), True
        elif kind == "t":
            templates = [organ.unclear]
        elif code:
            templates, ask = code.split("+"), kind == "q"
            if code == "C22.1" and any(re.search(r"extra|peri-?hilar|hilar|CBD|common|distal|總膽管", one.text, re.I) for one in mine):
                templates = ["C24.0"]
        else:
            templates = [each for each in templates if each] or [whole]
        found.append(_Primary(key, kind, side, tuple(filter(None, templates)), bool(parts), ask, start, end))
    return [one for one in found if one.codes]


def _merged(found: list[_Primary]) -> list[_Primary]:
    """同一個腫瘤寫了兩次（「left breast cancer, UOQ, IDC」）：併成寫得比較明確的那一個。"""
    kept: list[_Primary] = []
    for one in found:
        for n, other in enumerate(kept):
            alike = one.organ == other.organ and (not one.side or not other.side or one.side == other.side)
            if alike and (one.kind in "msu" and other.kind in "msu" or {one.kind, other.kind} in ({"t", "b"}, {"t", "m"}, {"t", "s"}, {"t", "u"})) and not (one.exact and other.exact and one.codes != other.codes):
                best = max((other, one), key=lambda each: ("tbsum".index(each.kind), each.exact, len(each.codes[0].replace("C22.9", "")) > 0 and each.codes != ("C22.9",)))
                kept[n] = best._replace(side=one.side or other.side, start=other.start, end=other.end)
                break
        else:
            kept.append(one)
    for organ in {one.organ for one in kept}:                       # 「雙側乳癌（右 IDC、左 DCIS）」
        if {"R", "L"} <= {one.side for one in kept if one.organ == organ}:
            kept = [one for one in kept if one.organ != organ or one.side != "B"]
    return kept


def find(clause: str, skin: bool = False) -> list[Tumour]:
    """一句話裡的內臟腫瘤和轉移，照順序。`skin`：皮膚科勾選時，嘴唇的癌照皮膚科原本的規則。"""
    if not _WORTH.search(clause):
        return []
    clause = _GRANULAR.sub(lambda m: "·" * len(m[0]), clause)       # 索引：軟組織良性腫瘤，不是「某器官長了東西」
    tokens = _split(clause)
    lip = any(one.kind == "site" and one.value == "lip" for one in tokens) and bool(_OF_SKIN.search(clause) or skin and re.search(r"SCC|squamous|鱗狀|in[- ]situ|原位", clause, re.I))
    used: set[int] = set()
    first = _primaries(tokens, set(used), clause)
    side = next((one.side for one in first if one.side in ("R", "L")), "")
    spread = _spreads(tokens, used, side)
    if re.search("merkel", clause, re.I):                          # 轉移的 Merkel cell carcinoma 有自己的代碼
        spread = [(start, end, ("C7B.1",) if codes else ()) for start, end, codes in spread]
    primaries = [] if lip else _primaries(tokens, used, clause)
    text = _TOLD_FROM.search(clause)
    if text and spread and not any(one.start >= text.start() for one in primaries):       # 「liver metastasis from colon」
        after = next((one for one in tokens if one.start >= text.end() - 1 and one.kind in ("site", "part") and (one.kind == "site" or _whole(one))), None)
        if after and after.start - text.end() < 12:
            organ = ORGANS[after.value if after.kind == "site" else _whole(after)]
            part = next((part.codes[0] for part in organ.parts if part.pattern.fullmatch(after.text)), organ.malignant)
            primaries.append(_Primary(organ.key, "m", "", (part,), False, False, after.start, after.end))
    elif spread and not primaries and (after := next((one for one in tokens if one.kind == "site" and ORGANS[one.value].malignant and re.match(r"\s*(?:origin|primary|原發)(?![A-Za-z])", clause[one.end:], re.I)), None)):
        primaries.append(_Primary(after.value, "m", "", (ORGANS[after.value].malignant,), False, False, after.start, after.end))      # 「bone metastases, breast origin」
    every, primaries = primaries, _merged(primaries)
    regional = any(one.organ == "breast" for one in primaries)
    spread = [(start, end, ("C77.3",) if regional and codes == ("C77.9",) else codes) for start, end, codes in spread]       # 「breast ca, LN(+) 3/12」是腋下，沒寫清楚：下面會列出來問
    found = [Tumour(start, end, codes, codes == ("C77.3",) and not re.search("axill|腋", clause, re.I) or any(code[:3] == "C77" for code in codes) and not _NODE.search(clause), active=True) for start, end, codes in spread]      # 「neck metastasis」沒說是淋巴結：要問
    over = is_over(clause)
    active = not over and (is_active(clause) or bool(spread))
    if over:                                                        # 「liver mets resected 2024, CR now」
        found = [one._replace(treated=True, active=False) for one in found]
    behind = set()                                                  # 「adrenal metastasis, Lt, from lung cancer」：左右說的是轉移
    for n, one in enumerate(found):
        if len(one.codes) == 1 and one.codes[0] in ("C78.00", "C79.00", "C79.60", "C79.70") and (m := _SIDE_ALONE.match(clause, one.end)):
            behind.add(m.start())
            found[n] = one._replace(codes=(one.codes[0][:-1] + ("1" if m[1] or m[3] or m[5] else "2"),))
    for one in primaries:
        organ = ORGANS[one.organ]
        side = one.side
        if not side and "#" in one.codes[0] and sum(each.organ == one.organ for each in primaries) == 1:
            sides = {"R" if m[1] or m[3] or m[5] or m[7] or m[9] or m[11] else "L" for m in _SIDE_OF_SURGERY.finditer(clause)}
            sides = sides or {"R" if m[1] or m[3] or m[5] else "L" for m in _SIDE_ALONE.finditer(clause) if m.start() not in behind}
            sides = sides or {before.value for before, site in zip(tokens, tokens[1:], strict=False) if before.kind == "side" and before.value in "RL" and site.kind == "site" and site.value == one.organ}      # 「Rt breast mass, path: IDC」
            side = sides.pop() if len(sides) == 1 else ""
        lobes = {(m[1] or m[2]).upper() for m in _LOBE_TAKEN.finditer(clause)}
        if one.organ == "lung" and one.kind == "m" and not one.exact and len(lobes) == 1:       # 「lung cancer s/p LUL lobectomy」
            lobe = lobes.pop()
            side, one = lobe[0], one._replace(codes=({"U": "C34.1#0-", "M": "C34.2", "L": "C34.3#0-"}[lobe[1]],))
        codes = tuple(dict.fromkeys(code for template in one.codes for code in _sided(template, side)))
        if one.organ == "breast" and one.kind == "m" and _MALE.search(clause):
            codes = tuple(f"{code[:5]}2{code[6:]}" for code in codes)
        history = "" if one.kind not in "ms" and one.kind != "gist" else organ.history if one.kind != "s" else _WAS_IN_SITU.get(codes[0][:3], "Z86.008")
        found.append(Tumour(one.start, one.end, codes, one.ask, history, (over or not active and bool(_AFTER_ITS_SURGERY[0].search(clause[:one.start]) and _AFTER_ITS_SURGERY[1].match(clause, one.end))) and one.kind not in ("b", "t", "u", "neuro"), active and not over))      # 「scar after breast cancer surgery」說的是以前
    found += [Tumour(one.start, one.end, ()) for one in every if not any((one.start, one.end) == (each.start, each.end) for each in primaries)]
    if unknown := next((one for one in tokens if one.kind == "unknown"), None):
        found.append(Tumour(unknown.start, unknown.end, ("C80.1",), active=active))
    if any(one.codes for one in (primaries if skin else found)) or unknown:                             # 旁邊沒寫器官的「SCC」「adenocarcinoma」說的是同一個腫瘤，不是皮膚癌
        found += [Tumour(one.start, one.end, ()) for n, one in enumerate(tokens) if one.kind == "head" and n not in used and one.value[0] in "ms" and not re.search("merkel|basal|sebaceous|adnexal|porocarc", clause, re.I) and not any(each.start < one.end and one.start < each.end for each in found)]
    clean: list[Tumour] = []
    for one in sorted(found, key=lambda one: (one.start, not one.codes, -one.end)):
        if not any(one.start < each.end and each.start < one.end for each in clean):
            clean.append(one)
        elif one.codes:                                             # 同一段字說了兩個（「cancer of cecum and sigmoid」）
            n = next(n for n, each in enumerate(clean) if one.start < each.end and each.start < one.end)
            clean[n] = clean[n]._replace(codes=tuple(dict.fromkeys((*clean[n].codes, *one.codes))), end=max(one.end, clean[n].end))
    return clean


_GRANULAR = re.compile(r"(?<!malignant )granular[- ]cell tumou?rs?", re.I)
_OF_SKIN = re.compile(r"adnexal|sebaceous|porocarc|sweat gland|eccrine|apocrine|trichilemm|hidradenocarc|merkel|梅克爾|皮脂腺|汗腺", re.I)        # 長在嘴唇上也是皮膚癌（C44.0-、C4A.0），不是唇癌
_TOLD_FROM = re.compile(r"\bfrom\b|來自|\bprimary\s*[:：]|原發\s*[:：]", re.I)
_NODE = re.compile(r"L ?/?N|node|nodal|LAP|lymph|淋巴|supraclav|axill|SCF|鎖骨上|腋", re.I)
_MALE = re.compile(r"\bmale\b|男性", re.I)
_WAS_IN_SITU = {"D05": "Z86.000", "D06": "Z86.001", "D00": "Z86.003", "D01": "Z86.004", "D02": "Z86.005"}
_WORTH = re.compile(r"cancer|paget|breast FAs?\b|thymoma|UTUC|upper (?:urinary )?tract|\bca\b|carcinom|adeno|malignan|metasta|\bmets?\b|\bmeta\b|seeding|sarcom|tumou?r|neoplasm|blastoma|glioma|astrocyt|papillom|phyllod|hepatoma|cyto?ma|unknown primary|\b(?:SCC|SqCC|HCC|RCC|NPC|S?N?S?CLC|IDC|ILC|TNBC|DCIS|LCIS|CIS|GIST|NETs?|carcinoid|UC|TCC|GBM|(?-i:CUP)|Klatskin\w*)\b|LN\s*\(\+\)|癌|瘤|轉移|原發", re.I)


def rougher(code: str, other: str) -> bool:
    """`code` 只是比較籠統的 `other`：C50.911（沒寫哪一象限）和 C50.411、C34.90 和 C34.11。"""
    if code == other or code[:3] != other[:3] or len(code) != len(other):
        return False
    return code == "D12.6" or all(a == b or n > 3 and a in ("9" if n == 4 else "09") for n, (a, b) in enumerate(zip(code, other, strict=False)))


def every_code() -> Iterable[str]:
    """這裡會用到的代碼。"""
    told = [code for organ in ORGANS.values() for code in (*organ[1:7], *(code for part in organ.parts for code in part.codes))] + [code for _said, _organ, code, _kind in _NAMED_ROWS if "+" not in code]
    codes = {code for template in told if template for side in ("", "R", "L", "B") for code in _sided(template, side)} | {code for code, _said in _NODES}
    codes |= {f"{kind}.{tail}" for kind in ("C7A", "D3A") for tail in (*_NEURO.values(), "8")} | {f"C49.A{n}" for n in (*_GIST.values(), "9")} | {*_WAS_IN_SITU.values(), "Z86.008", "C80.1", "C77.9", "C7B.1"}
    return codes | {f"{code[:5]}2{code[6:]}" for code in codes if code[:3] == "C50"}
