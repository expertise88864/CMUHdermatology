"""讀到診斷之後再看一次：官方名稱裡有沒有更貼近病歷寫法的代碼（`notes.py` 最後一步呼叫）。

使用者定案（2026-12-28）：
  * 病歷寫了左右、上下眼瞼：直接用那一個代碼。
  * 類型、嚴重度、急慢性、分期、合併某某：放在 `Finding.better`，視窗給「建議改成…」一鍵。
    其他科（2026-12-29）：寫在同一句診斷裡的直接用（`written_out`），視窗可以改回來；皮膚科照舊按了才換。
  * 官方規定兩個病只用一個代碼、而且逐條看過的（`partners.JOINED`）：直接合併。
  * 同一件事勾了兩次（`partners.REPEATS`）：只勾比較明確的，另一個列出來。
  * 代碼名稱寫「無某某」或另一種類型，病歷卻寫有：列出來、不先勾，原因寫在 `Finding.against`。
  * 官方規定病因在前的（`partners.first`）：病因排前面。

不逐字補病名：候選代碼取自官方名稱、包含名稱和英文索引，多出來的每一個字都要寫在這個病旁邊，
而且不在「沒有、r/o、家人、以前、如果」後面，也不是在形容別的東西。
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from functools import lru_cache
from typing import TYPE_CHECKING, Any, NamedTuple

from . import narrow, partners, specialty, words
from .book import Book, visit
from .quick import change, rule

if TYPE_CHECKING:
    from .notes import Finding


class Better(NamedTuple):
    """「建議改成 code name」。`because`：病歷裡寫的字；`drops`：改了之後不必再勾的代碼。"""
    code: str
    name: str
    because: str
    drops: tuple[str, ...] = ()
    also: tuple[tuple[str, str], ...] = ()      # 官方要一起寫的另一個（阿茲海默症＋失智）：代碼和名稱


#: 型別、輕重就寫在同一句診斷裡時（「MDD, single episode, severe」）直接用，不用再點一下（使用者 2026-12-29 同意）
DIRECT = True
_NOT_DIRECT = rule(r"E(?:0[89]|1[013])|[ST]\d")                 # 糖尿病「uncontrolled」說的是什麼還要問；外傷另有規則


def written_out(found: Sequence[Finding], names: Mapping[str, str]) -> list[Finding]:
    """`DIRECT` 打開時：同一句寫明的型別、輕重直接換成那個代碼；和別的病合成的（「甲＋乙」）仍然只建議。"""
    done: list[Finding] = []
    dropped: set[str] = set()
    for one in found:
        more = one.better
        if more is None or one.spare or one.unsure or one.skin or "＋" in more.because or more.code[:3] != one.code[:3] or _NOT_DIRECT.match(one.code):
            done.append(one)
            continue
        done.append(one._replace(code=more.code, name=names.get(more.code, more.name), better=None, plain=(one.code, one.name, more) if more.code != one.code else None))
        dropped |= {*more.drops}
        done += [one._replace(code=code, name=name, better=None) for code, name in more.also if not any(not each.spare and (each.code == code or code[:3] == each.code[:3] == "F02") for each in found)]
    kept: dict[str, Finding] = {}
    for one in done:
        if one.code in dropped:
            continue
        if one.code not in kept or kept[one.code].spare and not one.spare:
            kept[one.code] = one
    return list(kept.values())


# ── 用字 ──
_COMPLICATED = rule(r"E(?:08|09|1[013])\.[2-6]")          # 糖尿病的併發症，一種寫一個代碼
SIDES = frozenset(("right", "left", "bilateral"))
_LIDS = frozenset(("upper", "lower", "eyelid", "eye"))
#: 形容詞：後面緊接著別的東西時，說的是那個東西（mild anxiety、left shoulder）
_LOOSE = SIDES | frozenset("acute chronic subacute mild moderate severe partial incomplete complete total recurrent persistent permanent intermittent paroxysmal primary secondary "
                           "upper lower internal external major minor single multiple early late open closed active inactive small large".split())
#: 只能是其中一種的
_ONE_OF = tuple(frozenset(some.split()) for some in ("mild moderate severe", "stage1 stage2 stage3 stage4", "type1 type2", "partial complete", "incomplete complete", "proliferative nonproliferative", "exudative nonexudative", "single recurrent"))
_AGAINST = (*_ONE_OF, *(frozenset(some.split()) for some in ("acute chronic", "acute subacute", "chronic subacute", "right left", "internal external")))
#: 官方名稱裡這些字不必寫在病歷上
_STOP = frozenset("of the a an in on at to for by from as is are or and nos nec region regions site sites part parts side area joint type form forms specified unspecified classified classifiable elsewhere not "
                  "disease disorder syndrome condition status current level body stage severity degree grade episode with due associated related other mention without except where stated so any having affecting involving".split())
_LINKS = frozenset(("with", "due", "and", "or", "in", "without"))
_WORDS = {one: new for new, some in (row.split("=") for row in (
    "exacerbation=exacerbated,exacerbating relapse=relapsed,relapsing hemorrhage=bleeding,bleed,hemorrhagic obstruction=obstructed,obstructing perforation=perforated,perforating rupture=ruptured calculus=stone,lithiasis,calculous "
    "control=controlled diabetes=diabete,diabetic,dm kidney=renal ureter=ureteral,ureteric liver=hepatic lung=pulmonary heart=cardiac testis=testicle,testicular stomach=gastric duodenum=duodenal esophagus=esophageal bladder=vesical depression=depressive psychotic=psychosis manic=mania "
    "cancer=carcinoma,neoplasm,tumor,malignant infarction=infarct embolism=embolic,embolus thrombosis=thrombotic,thrombus,thrombosed occlusion=occluded,occlusive stenosis=stenotic insufficiency=regurgitation,incompetence neuropathy=neuropathic "
    "bilateral=both,bil,bilat dust=mite,hdm uveal=uveitis femur=femoral tibia=tibial cerebral=brain remission=cr disc=disk,intervertebral antrum=antral sicca=kcs paralysis=palsy abscess=abscessed gangrene=gangrenous "
    "mild=mildly moderate=moderately severe=severely proliferative=pdr nonproliferative=npdr nerve=neural headache=ha membranous=mn tophus=tophaceous,tophi catatonic=catatonia melancholic=melancholia").split()) for one in some.split(",")}
_EYE = rule(r"H[0-5]|E1[0-3]\.3|E1[013]\.9|B02\.3|D3?1|C69")
#: 病歷和官方名稱都先改成同一種寫法
_BOTH = tuple((rule(pattern), f" {new} ") for pattern, new in (
    (r"\bnon[- ]", "non"), (r"\bcholelithiasis\b|\bgall ?(?:bladder )?stones?\b|\bgb stones?\b", "gallbladder calculus"), (r"\bcholedocholithiasis\b|\bcbd stones?\b", "bile duct calculus"), (r"\bcommon bile duct\b", "bile duct"),
    (r"\bterminal ileum\b|\bile(?:um|al|itis)\b|\bsmall (?:bowel|intestine)\b", "smallintestine intestine"), (r"\blarge (?:bowel|intestine)\b|\bcolon(?:ic)?\b", "largeintestine intestine"),
    (r"\b(?:in )?(?:complete remission|full remission)\b", "full remission"), (r"\bun?able to\b", ""), (r"\bmacular? (?:o?edema)\b", "macularedema"), (r"\bloss of consciousness\b", "lossconsciousness"),
    (r"\bstatus asthmaticus\b", "asthmaticus"), (r"\b(?:status )migrainosus\b", "migrainosus"), (r"\bosteonecrosis\b|\b(?:avascular|aseptic) necrosis\b|\bavn\b|\bonfh\b", "aseptic osteonecrosis"), (r"\btype (?:1|i)\b", "type1"), (r"\btype (?:2|ii)\b", "type2"), (r"\bdiet[- ]control(?:led)?\b", "diet controlled"), (r"\bself[- ]harm\b", "selfharm"), (r"\brheumatoid factor\b", "rheumatoidfactor"),
))
#: 只在病歷上會這樣寫的
_NOTE = tuple((rule(pattern, flags), f" {new} ") for pattern, flags, new in (
    (r"\bw/o\b", re.I, "without"), (r"\bw/(?!o\b)", re.I, "with"), (r"\bAE\b|acute(?:ly)? exacerbat\w+|急性(?:發作|惡化)", 0, "acute exacerbation"), (r"\bPDR\b", 0, "proliferative retinopathy"), (r"\bNPDR\b", 0, "nonproliferative retinopathy"),
    (r"\b(?:CSME|DME|CME)\b|黃斑部?水腫", 0, "macularedema"), (r"\bCNV\b", 0, "choroidal neovascularization"), (r"\bT2DM\b", 0, "type 2 dm"), (r"\bT1DM\b", 0, "type 1 dm"),
    (r"\bE\.? ?coli\b", 0, "escherichia coli"), (r"\bK\.? pneumoniae\b", 0, "klebsiella pneumoniae"), (r"\bMRSA\b", 0, "methicillin resistant staphylococcus aureus"), (r"\bMSSA\b", 0, "methicillin susceptible staphylococcus aureus"), (r"\bRSV\b", 0, "respiratory syncytial virus"),
    (r"\bUOQ\b", 0, "upper outer quadrant"), (r"\bUIQ\b", 0, "upper inner quadrant"), (r"\bLOQ\b", 0, "lower outer quadrant"), (r"\bLIQ\b", 0, "lower inner quadrant"),
    (r"\bC\s?([2-7])\s*[-/~]\s*C?\s?([3-7])\b", 0, r"c\1 c\2"), (r"\bL\s?[1-5]\s*[-/~]\s*S\s?1\b", 0, "lumbosacral"), (r"\bL\s?[1-5]\s*[-/~]\s*L?\s?[2-5]\b", 0, "lumbar"),
    (r"\bsero-?positive\b|\b(?:RF|anti-?CCP)\s*(?:\(\+\)|\+|positive)", re.I, "rheumatoidfactor"), (r"\bsero-?negative\b|\bRF\s*(?:\(-\)|negative)", re.I, "without rheumatoidfactor"),
    (r"\bsciatica\b|坐骨神經痛|神經根(?:病變|壓迫)", re.I, "radiculopathy"), (r"\bin CR\b", 0, "in remission"), (r"\bRUOQ\b", 0, "right upper outer quadrant"), (r"\bLUOQ\b", 0, "left upper outer quadrant"),
    (r"亞急性", 0, "subacute"), (r"急性", 0, "acute"), (r"慢性", 0, "chronic"), (r"復發性?|反覆性?", 0, "recurrent"), (r"持續性", 0, "persistent"), (r"間歇性", 0, "intermittent"), (r"陣發性", 0, "paroxysmal"),
    (r"輕度|輕微", 0, "mild"), (r"中重度", 0, ""), (r"中度", 0, "moderate"), (r"重度|嚴重", 0, "severe"), (r"出血", 0, "hemorrhage"), (r"阻塞", 0, "obstruction"), (r"穿孔", 0, "perforation"), (r"緩解", 0, "remission"), (r"合併|併有?|伴有?", 0, "with"),
))
_EYES = tuple((rule(pattern), f" {new} ") for pattern, new in ((r"\bO\.?D\.?(?![A-Za-z])", "right eye"), (r"\bO\.?S\.?(?![A-Za-z])", "left eye"), (r"\b(?:O\.?U|ou)\b\.?", "bilateral eye"),
                                                                   (r"\bRUL\b", "right upper eyelid"), (r"\bRLL\b", "right lower eyelid"), (r"\bLUL\b", "left upper eyelid"), (r"\bLLL\b", "left lower eyelid")))
_EARS = tuple((rule(pattern), f" {new} ") for pattern, new in ((r"\bA\.?D\.?(?![A-Za-z])", "right ear"), (r"\bA\.?S\.?(?![A-Za-z])", "left ear"), (r"\bA\.?U\.?(?![A-Za-z])", "bilateral ear")))
_BOWEL = ((rule(r"\b(?:sigmoid|cecum|cecal|(?:ascending|transverse|descending|right|left)[- ]colon)\b|乙狀結腸|大腸", re.I), " large intestine "),)
_HILUM = ((rule(r"\bhil(?:um|ar|us)\b|肺門", re.I), " main "),)
_LOBES = tuple((rule(pattern), f" {new} ") for pattern, new in ((r"\bRUL\b", "right upper lobe"), (r"\bRML\b", "right middle lobe"), (r"\bRLL\b", "right lower lobe"), (r"\bLUL\b", "left upper lobe"), (r"\bLLL\b", "left lower lobe")))
_SHORT_SIDES = ((rule(r"(?<![A-Za-z/])(?:Rt|R't|R)(?![A-Za-z/])\.?(?!/)"), " right "), (rule(r"(?<![A-Za-z/])(?:Lt|L't|L)(?![A-Za-z/])\.?(?!/)(?!\s?\d)"), " left "))
#: 血糖控制不好：索引「Diabetes, poorly controlled / out of control」就是 with hyperglycemia
_SUGAR = rule(r"\b(?:poor(?:ly)?|inadequate(?:ly)?|out of|un)[ -]?control(?:led)?\b|控制不[佳良好]|\bhyperglyc[a-z]+", re.I)
_COLLAPSED = rule(r"\b(?:compression|vertebral|fragility) (?:fx|fractures?)\b|壓迫性骨折", re.I)
#: N40.1 的 use additional code 列的症狀
_VOIDING = rule(r"\bLUTS\b|\bnocturia\b|\b(?:urinary )?(?:frequency|urgency|hesitancy|retention|straining)\b|\bweak (?:urine |urinary )?stream\b|\bincomplete (?:bladder )?emptying\b|\bAUR\b|夜尿|頻尿|尿流細|尿滯留|解尿困難", re.I)
_STUBBORN = rule(r"\b(?:refractory|pharmaco-?resistant|drug-?resistant|medically intractable)\b|頑固|難治", re.I)          # G40、G43 的註解：等於 intractable

# ── 哪些話不能當成這一次、這個人有的 ──
_NO = rule(r"\b(?:without|no|not|never|den(?:y|ies|ied)|free of|negative for)\b|沒有?|無|否認|未(?!明)|不(?=[像是伴合])", re.I)
_MAYBE = rule(r"\br\s*/\s*o\b|\brule[- ]?out\b|\bsusp\w*|\b(?:possibl[ey]|probabl[ey]|likely|maybe|query|risk|prevent\w*|avoid\w*|if|when|unless|until|in case|should|may|might|could|would|will|family|h/o|hx|history|previous(?:ly)?|prior|last|former(?:ly)?|"
                    r"s/p|status post|post|after|before|since|refer\w*|consult\w*|vs|versus|exclud\w*|monitor|watch|check|arrange|schedule[sd]?|consider\w*|plan\w*|screen\w*|educat\w*|explain\w*|inform\w*|worr\w*|fear\w*|afraid|concern\w*|resolved?|recovered|healed|than|old|"
                    r"mother|father|parents?|brother|sister|son|daughter|wife|husband|sibling|grand\w+|mom|dad|FH|aunt|uncle|for|target|goal|against|evaluat\w*|assess\w*|survey|discuss\w*|cause[sd]?|progress\w* to)\b|[?？]|若|如果|如有|萬一|疑|可能|預防|避免|排除|家族|家人|媽|爸|父|母|兄|哥|弟|姊|姐|妹|祖|外公|外婆|阿公|阿嬤|爺|奶奶|姑|叔|伯|舅|阿姨|"
                    r"兒子|女兒|先生|太太|以前|過去|曾|之前|上次|去年|前年|注意|小心|轉[介診]|會診|安排|考慮|擔心|怕|衛教|追蹤|檢查|打算|預計", re.I)
_GONE = rule(r"\([-−–]\)|(?<=[A-Za-z])\s*[-−–](?=\s*(?:$|[,，;；)]))|\b(?:neg(?:ative)?|absent|unlikely|ruled? out|excluded|resolved|subsided|recovered|healed|denied|declined|ago|normal|improved to|not (?:seen|noted|found|present|likely|evident))\b|\b(?:19|20)\d\d\b(?!\s*/)|已[好癒]|痊癒|陰性|正常|年前|個月前|不明顯", re.I)
_PIECE = rule(r"[,，、;；\[\]:：]|[(（](?!\s*[-−–+]+\s*[)）])|(?<![-−–+])[)）]|(?<=\s)[-–—>→]+(?=\s)|\bbut\b|但", re.I)
_LINE = rule(r"\n|;|；|。|(?<![A-Za-z0-9.])\d{1,2}[.)](?!\d)|(?<=[A-Za-z一-鿿)]{2})\.(?=\s|$)")
_GAP = rule(r"[,，;；、/+&]|\band\b|\bwith\b|\bw/|合併|及|和|與", re.I)
#: 兩個病寫在一起：「A with B」「A + B」
_TOGETHER = rule(r"\W*(?:(?:and|with|w/|c|c/w|complicated (?:by|with)|due to|related to|in)\b|合併|併|伴|及|和|與)?\W*", re.I)

# ── 官方名稱 ──
#: 沒寫也算的部分：未明示、無某某、單次發作；照索引，NPDR 沒寫程度是輕度、視網膜靜脈阻塞沒寫是穩定；婦科的病不會寫女性
_DEFAULTS = rule(r", unspecified [a-z]+(?=,|$)|\bstage \d through stage \d\b|\([^)]*\)|\[[^\]]*\]|\b\w+ or unspecified\b|,?\s*(?:(?:with|of|in)\s+)?\bunspecified(?:\s+(?:as|whether)\b[^,]*|\s+(?:eye|site|ear|side|severity|organism|limb|deep veins of|parts? of|morphologic changes|lower extremity|upper limb|stage|type of))*|"
                       r",?\s*(?:not having achieved remission|not intractable|not specified as [a-z ]+|not elsewhere classified|uncomplicated|single episode|initial encounter|(?<=, )stable\b|mild (?=nonproliferative)|(?:involving )?(?:other )?coronary artery of|\bfemale(?= )|idiopathic (?=aseptic)|\bbrain(?=, unspecified))", re.I)
_WITHOUT = rule(r",?\s*\bwithout (?:mention of |current |\(acute\) |acute )?([^,]*?)(?=,| without | with |$)", re.I)
_OTHER = rule(r"\bother\b(?! and unspecified| diseases classified elsewhere| coronary artery of)", re.I)
_ALTERNATIVE = rule(r"\b([a-z]+) (?:or|and or|and/or) ([a-z]+)\b")
_PLAINLY = rule(r"\bcomplications?\b|\buncomplicated\b", re.I)


#: 說的是旁邊那個病的細節，不當成另一個病名把句子切開
_DETAIL = rule(rf"PDR|NPDR|DME|CSME|CME|CNV|RSV|MRSA|MSSA|E\.? ?coli|{_VOIDING.pattern}")


class _Row(NamedTuple):
    """一個代碼。`ways`：幾種寫法，每一種是（一定要寫的字, 寫一個就可以的字）；`whole`：名稱裡所有的字；`lacks`：名稱說「沒有」的；`bare`：只看名稱，不看索引；`either`：「X or Y」寫一個就可以；`blank`：「unspecified ear」的 ear；`says`：不算「未明示、尚未緩解」這些預設的字。"""
    code: str
    name: str
    ways: tuple[tuple[frozenset[str], tuple[frozenset[str], ...]], ...]
    whole: frozenset[str]
    core: frozenset[str]
    lacks: tuple[frozenset[str], ...]
    vague: int
    other: bool
    bare: frozenset[str]
    either: tuple[frozenset[str], ...]
    blank: frozenset[str]
    says: frozenset[str]


class _Near(NamedTuple):
    """這個病旁邊的一小段。`own`：病名就在這一段裡；`words`：確定有的字，照順序；`no`：寫著沒有的；`sure`：病名前面沒有「r/o、檢查、追蹤」。"""
    own: bool
    text: str
    words: tuple[str, ...]
    no: frozenset[str]
    sure: bool = True


Key = tuple[str, str]


def _key(one: Finding) -> Key:
    return one.code, one.text


def _agreed(found: Sequence[tuple[_Row, str] | None]) -> tuple[_Row, str] | None:
    """每一處都找到，而且是同一個代碼。"""
    sure = [one for one in found if one]
    return sure[0] if sure and len(sure) == len(found) and len({row.code for row, _text in sure}) == 1 else None


def _split(text: str) -> tuple[str, ...]:
    """整理成比對用的字，照原來的順序。"""
    text = narrow._normal(text.lower().replace("’", "'"))
    text = change(_BOTH, text)
    found = []
    for part in re.findall(r"[a-z]+\d*|\d+[a-z]?", re.sub(r"'s\b", "", text)):
        root = words.root(part)
        found.append(re.sub(r"^degree(?=\d)", "stage", _WORDS.get(part) or _WORDS.get(root, root)))
    return tuple(found)


@lru_cache(maxsize=1 << 14)
def _bag(text: str) -> frozenset[str]:
    return frozenset(_split(text)) - _STOP


class Again:
    """只存每一類（代碼前三碼）的官方文字；用到哪一類才整理哪一類。"""

    def __init__(self, book: Book) -> None:
        terms: dict[str, list[str]] = {}
        for term, code in book.terms:
            if " " in term:
                terms.setdefault(code, []).append(term)
        texts: dict[str, tuple[list[str], list[str]]] = {}
        for code, english, chinese in zip(book.codes, book.english, book.chinese, strict=True):
            if code[0] in "ABCDEFGHIJKLMNOQ" and not visit(code):
                for part, text in zip(texts.setdefault(code[:3], ([], [])), (chinese, "\t".join((code, english, *terms.get(code, ())))), strict=True):
                    part.append(text)
        self._texts = {family: ("\n".join(chinese), "\n".join(english)) for family, (chinese, english) in texts.items()}     # 中英文分開放，省一半記憶體
        self._names = {code: book.chinese[book.row[code]] for code in partners.CODES}
        self._ready: dict[str, dict[str, _Row]] = {}

    # ── 官方名稱 ──
    def _family(self, family: str) -> Mapping[str, _Row]:
        if family not in self._ready:
            self._ready[family] = {row.code: row for row in map(self._row, *(text.split("\n") for text in self._texts[family]))} if family in self._texts else {}
        return self._ready[family]

    @staticmethod
    def _row(chinese: str, line: str) -> _Row:
        code, english, *terms = line.split("\t")
        lower = english.lower()
        lacks = tuple(bag for m in _WITHOUT.finditer(lower) for part in re.split(r"\bor\b|\band\b", m[1]) if (bag := _bag(part)))
        core = _DEFAULTS.sub(" ", _WITHOUT.sub(" ", lower))
        other = bool(_OTHER.search(lower))
        ways, whole = [], set(_split(_WITHOUT.sub(" ", lower)))
        for text in (*(() if other else (core,)), *(term for term in terms if not re.search(r"\bspecified\b", term))):
            text = _WITHOUT.sub(" ", text)
            alternatives = tuple(frozenset((_split(a)[0], _split(b)[0])) for a, b in _ALTERNATIVE.findall(text) if _split(a) and _split(b))
            bag = _bag(text)
            whole |= bag
            if way := (bag - frozenset().union(*alternatives), alternatives):
                ways.append(way)
        either = tuple(frozenset((_split(a)[0], _split(b)[0])) for a, b in _ALTERNATIVE.findall(core) if _split(a) and _split(b))
        return _Row(code, chinese, tuple(dict.fromkeys(ways)), frozenset(whole), _bag(core), lacks, len(re.findall("nspecified", english)), other, _bag(_WITHOUT.sub(" ", lower)), either, frozenset(word for part in re.findall(r"unspecified (\w+)", lower) for word in _split(part)), _bag(core).union(*(need.union(*some) for need, some in ways)))

    def _rows(self, code: str) -> Iterator[_Row]:
        for family in (code[:3], *partners.NEXT.get(code[:3], ())):
            yield from self._family(family).values()

    def _of(self, code: str) -> _Row | None:
        return self._family(code[:3]).get(code)

    # ── 病歷 ──
    @staticmethod
    def _near(line: str, start: int, end: int, marks: Sequence[tuple[int, int]], code: str) -> list[_Near]:
        """從這個病名往兩邊，到別的病名為止，一小段一小段的。"""
        at = marks.index((start, end))

        def cut(n: int) -> int:                                     # 第 n 個和下一個病名之間：從最後一個標點、with 切開
            gaps = list(_GAP.finditer(line, marks[n][1], marks[n + 1][0]))
            return gaps[-1].start() if gaps else marks[n + 1][0]
        low, high = cut(at - 1) if at else 0, cut(at) if at + 1 < len(marks) else len(line)
        found, place, hung = [], low, False
        for stop in (*_PIECE.finditer(line, low, high), None):
            to = stop.start() if stop else high
            if start < to and place < end and not (place <= start and end <= to):          # 病名自己有標點
                continue
            own = place <= start and end <= to
            piece, name = line[place:to], (line[start:end] if own else "")
            place = stop.end() if stop else high
            if piece.strip() and not (hung and not own):                                   # 「target: full remission」
                found.append(_piece(piece, name, code))
            hung = bool(stop and stop[0] in ":：" and _MAYBE.search(piece))
        return found

    @staticmethod
    def _said(near: Sequence[_Near], allowed: frozenset[str]) -> tuple[frozenset[str], str]:
        """確定在說這個病的字，和原文。別的小段只要說到別的東西，就整段不算。"""
        found: set[str] = set()
        texts = []
        for piece in near:
            names = [word for word in piece.words if word not in _STOP]
            if not piece.own and any(word not in allowed and word not in _LOOSE for word in names):
                continue
            for n, word in enumerate(piece.words):
                if word in _LOOSE and piece.own:
                    after = next((one for one in piece.words[n + 1:] if one in _LINKS or one not in _STOP and one not in _LOOSE), "with")
                    before = next((one for one in reversed(piece.words[:n]) if one in _LINKS or one not in _STOP and one not in _LOOSE), "with")
                    if after not in allowed and after not in _LINKS or after in _LINKS and before not in allowed and before not in _LINKS:
                        continue
                found.add(word)
            texts.append(piece.text)
        if {"right", "left"} <= found:
            found = found - {"right", "left"} | {"bilateral"}
        if len(found & SIDES) == 1 and "bilateral" not in found:
            found.add("unilateral")
        for group in _ONE_OF:
            if len(found & group) > 1:
                found -= group
        return frozenset(found) - _STOP, "，".join(texts)

    # ── 更貼近的代碼 ──
    def _sided(self, code: str, near: Sequence[_Near]) -> tuple[str, ...]:
        """病歷寫了左右、上下眼瞼：同一個病那一側的代碼。寫兩側、官方沒有「雙側」時是左右各一個。"""
        base = self._of(code)
        if base is None or not base.vague or specialty._SKIN.match(code) and code[0] != "H":
            return ()
        lids = bool(_EYE.match(code))
        details = SIDES | _LIDS if lids else SIDES
        said = self._said(near, base.whole | _LIDS if lids else base.whole)[0] & details
        if not said & SIDES or base.bare & SIDES:
            return ()
        rest = details | base.blank
        same = {row.bare & details: row.code for row in self._family(code[:3]).values()
                if row.bare - rest == base.bare - rest and row.vague < base.vague and len(row.code) == len(code)}

        def pick(side: str) -> str:
            lid = said & {"upper", "lower"} if len(said & {"upper", "lower"}) == 1 and any("eyelid" in one for one in same) else frozenset()
            fits = [new for key, new in same.items() if key & SIDES == {side} and key & {"upper", "lower"} == lid]
            return fits[0] if len(fits) == 1 else ""
        sides = said & SIDES
        found = tuple(map(pick, sides)) if len(sides) == 1 else ()
        if found == ("",) and sides == {"bilateral"} and not any("bilateral" in key for key in same):
            found = (pick("right"), pick("left"))
        return found if all(found) else ()

    def _closest(self, code: str, written: str, near: Sequence[_Near], beside: frozenset[str] = frozenset()) -> tuple[_Row, str] | None:
        """多出來的每個字都寫在旁邊的那一個；分不出高下就沒有。`beside`：寫在一起的另一個病的字，至少要用到一個。"""
        base = self._of(code)
        if base is None:
            return None
        said_here = frozenset(word for piece in near if piece.own for word in piece.words)
        opposite = frozenset(word for group in _AGAINST if (mine := base.core & group) and not mine & said_here and said_here & group for word in mine)
        core = base.core - opposite                                                         # 名稱預設「急性」，病歷寫慢性
        known = core | (_bag(_NO.split(written)[0]) & base.whole)
        sides = base.bare & SIDES
        either = frozenset().union(*base.either)
        family = frozenset().union(*(row.says for row in self._family(code[:3]).values()))
        fits = []
        written_here = frozenset(word for piece in near for word in piece.words)
        everything = written_here | beside | known | {"unilateral"}
        details = frozenset(word for piece in near if frozenset(piece.words) - _STOP - _LOOSE <= family for word in piece.words)      # 整段都是這一類官方名稱的字：一定是在說這個病
        details -= _STOP | _LOOSE | _LIDS | {"ear"} | known | beside
        no = frozenset().union(*(piece.no for piece in near))
        for row in self._rows(code):
            if row.code == code or not core - either <= row.says or not all(some & row.says for some in base.either) or not sides <= row.bare:
                continue
            ways = [need - known for need, some in row.ways if core - either <= row.core.union(need, *some) and need - known <= everything and all(one & everything for one in some)]
            if not ways:
                continue
            said, text = self._said(near, known | row.whole)
            if any(lack <= said | known | beside for lack in row.lacks) or not details | (said & family) <= row.whole | known or self._opposed(row, said):
                continue                                            # 名稱說沒有的、同一類的字寫了卻沒用到的、相反的
            here = said | beside
            for new in sorted(ways, key=len, reverse=True):
                if new - SIDES - _LIDS and new <= here and (not beside or new & beside - said) and not (row.bare & SIDES - known - said):
                    spare = sum(1 for lack in row.lacks if lack <= no)
                    fits.append(((-len(new) - spare, len(row.core - known - here), row.other, -row.vague, row.code[:3] != code[:3]), row, text))
                    break
        fits.sort(key=lambda one: (one[0], one[1].code))
        if not fits or len(fits) > 1 and fits[0][0] == fits[1][0]:
            return None
        best = fits[0][1]
        sided = self._sided(best.code, near)
        return (self._of(sided[0]) or best) if len(sided) == 1 else best, fits[0][2]

    def _opposed(self, row: _Row, said: frozenset[str]) -> frozenset[str]:
        """名稱是急性、第二型，病歷寫的卻是慢性、第一型：病歷寫的字。整類都是慢性的（COPD、CKD）不算。"""
        found = frozenset(word for group in _AGAINST if (mine := row.core & group) and not mine & said for word in said & group - row.bare)
        return found if found and not all(row.core & group <= each.core for group in _AGAINST if group & found for each in self._family(row.code[:3]).values()) else frozenset()

    def _clash(self, code: str, near: Sequence[_Near], others: Iterable[frozenset[str]]) -> str:
        """代碼名稱說「沒有」、或是另一種類型，病歷卻寫有：寫了什麼字。"""
        base = self._of(code)
        if base is None:
            return ""
        said, _text = self._said(near, frozenset().union(*(row.whole for row in self._family(code[:3]).values())))
        if opposed := self._opposed(base, said):
            return " ".join(sorted(opposed))
        for lack in base.lacks:
            lack -= {"pathological", "current"}
            if lack and (lack <= said or any(lack <= other for other in others)):
                return " ".join(sorted(lack))
        return ""

    # ── 整份病歷 ──
    def __call__(self, found: Sequence[Finding], seen: Sequence[Finding], fields: Sequence[str], have: Sequence[str], terms: Callable[[str], Sequence[tuple[int, int, Any]]]) -> list[Finding]:
        """`found`：讀到的診斷；`seen`：讀到的每一個（包含不確定、寫沒有的）；`fields`：處置、病史、徵候；`have`：原有診斷；`terms`：一句裡有哪些診斷。"""
        found = self._complicated(found)
        ticked = [one for one in found if not one.spare]
        if not ticked:
            return list(found)
        lines = [[line for line in _LINE.split(field) if line and line.strip()] for field in fields]
        marks: dict[str, str] = {}                                      # 病名 → 代碼前三碼
        for mention in seen:
            marks.update({part: mention.code[:3] for part in mention.text.split("＋") if part and not _DETAIL.fullmatch(part)})
        in_plan = {entry.code: line[start:end] for line in lines[0] for start, end, entry in reversed(terms(line))} if any(one.text not in fields[0] for one in ticked) else {}
        marks |= {text: code[:3] for code, text in in_plan.items() if text not in marks}
        places: dict[Key, list[list[_Near]]] = {}
        for one in ticked:                                              # 「T2DM＋retinopathy」：兩個字旁邊寫的都算
            text = one.text if one.text in fields[0] else in_plan.get(one.code, one.text)
            each = [self._places(part, lines, marks, one.code) for part in text.split("＋")]
            places[_key(one)] = [[piece for some in each for piece in some[0]]] if len(each) > 1 and all(len(some) == 1 for some in each) else each[0]
        new: list[Finding] = []
        for one in found:
            if one.spare or one.unsure:
                new.append(one)
                continue
            near = places.get(_key(one)) or []
            codes = {self._sided(one.code, some) for some in near} if near else set()
            sided = codes.pop() if len(codes) == 1 else ()
            for code in sided or (one.code,):
                row = self._of(code)
                new.append(one if code == one.code or row is None else one._replace(code=code, name=row.name, better=None))
                places[_key(new[-1])] = near
        new = self._joined(new, places, lines)
        new = self._once(new, have, {_key(one) for one in new if not self._sure(places.get(_key(one)))})
        new = [self._advised(one, new, places, lines) if not one.spare and not one.unsure else one for one in new]
        return self.in_order(self._where(new))

    @staticmethod
    def _where(found: Sequence[Finding]) -> list[Finding]:
        """建議要放在對的那一列：糖尿病的另一種併發症是「加上」，不是換掉；「A 不變，B 改成 C」放在 B 那一列。"""
        rows = list(found)
        for n, one in enumerate(rows):
            advice = one.better
            if advice is None:
                continue
            if _COMPLICATED.match(one.code) and _COMPLICATED.match(advice.code) and one.code[:3] == advice.code[:3] and one.code[:5] != advice.code[:5]:
                rows[n] = one._replace(better=Better(one.code, one.name, advice.because, (), ((advice.code, advice.name),)))
            elif advice.code == one.code and len(advice.also) == len(advice.drops) == 1:
                at = next((m for m, other in enumerate(rows) if other.code == advice.drops[0]), None)
                if at is not None:
                    rows[at] = rows[at]._replace(better=Better(*advice.also[0], advice.because))
                    rows[n] = one._replace(better=None)
        return rows

    def _complicated(self, found: Sequence[Finding]) -> list[Finding]:
        """「T2DM, mild NPDR」：勾「第二型糖尿病，未伴有併發症」、把併發症列在旁邊是相反的，對調。「T1DM with PDR」：併發症也是第一型。"""
        rows = list(found)
        kinds = {one.code[:3] for one in rows if one.code in ("E10.9", "E11.9", "E13.9") and not one.unsure}
        if len(kinds) == 1 and (kind := kinds.pop()) != "E11":
            names = self._family(kind)
            rows = [one._replace(code=new, name=names[new].name) if one.code[:4] == "E11." and (new := kind + one.code[3:]) in names and not re.search(r"2|II|二", one.text) else one for one in rows]
        for n, one in enumerate(rows):
            if re.match(r"E1[013]\.9$", one.code) and not one.spare and not one.unsure:
                same = [m for m, other in enumerate(rows) if other.spare and not other.unsure and not other.when and re.match(re.escape(one.code[:4]) + "[2-6]", other.code)]
                if same:
                    rows[n], rows[same[0]] = rows[same[0]]._replace(spare=False), one._replace(spare=True, against=rows[same[0]].text)
        return rows

    @staticmethod
    def _places(written: str, lines: Sequence[Sequence[str]], marks: Mapping[str, str], code: str) -> list[list[_Near]]:
        """這個病寫在哪裡：處置欄有寫就只看處置欄；只寫在病史、徵候的，要剛好只有一處。"""
        find = re.compile(rf"(?<![A-Za-z0-9]){re.escape(written)}(?![A-Za-z0-9])" if written.isascii() else re.escape(written))
        same = (code[:3], *partners.NEXT.get(code[:3], ())) if code[0] == "F" else ()             # 「Bipolar disorder, current episode manic」是同一個病
        names = sorted((mark for mark, family in marks.items() if family not in same and not (code[:3] == "M81" and _COLLAPSED.search(mark))), key=len, reverse=True)
        for n, group in enumerate((lines[0], [line for some in lines[1:] for line in some])):
            found = []
            for line in group:
                others: list[tuple[int, int]] | None = None             # 這一行別的病名，長的先；一行很多病名時只找一次
                for m in find.finditer(line):
                    if others is None:
                        others = [other.span() for mark in names for other in re.finditer(re.escape(mark), line)]
                    a, b = m.span()
                    taken, used = [(a, b)], bytearray(len(line))            # 哪幾個字已經屬於某個病名
                    used[a:b] = b"\1" * (b - a)
                    for start, end in others:
                        if used.find(1, start, end) < 0 and not start < a == b < end:
                            taken.append((start, end))
                            used[start:end] = b"\1" * (end - start)
                    found.append(Again._near(line, m.start(), m.end(), sorted(taken), code))
            if found:
                return found if not n or len(found) == 1 else []
        return []

    def _joined(self, found: list[Finding], places: dict[Key, list[list[_Near]]], lines: Sequence[Sequence[str]]) -> list[Finding]:
        """兩個都確定、官方只用一個代碼、逐條看過的（`partners._JOINED`）。寫在不同側的不算；標「?」的只建議。"""
        sure = [one for one in found if not one.spare and not one.unsure and self._sure(places.get(_key(one)))]
        for first in sure:
            for second in sure:
                if first is second or first not in found or second not in found:
                    continue
                hit = partners.joined(first.code, second.code)
                if hit is None or self._apart(places.get(_key(first)), places.get(_key(second))):
                    continue
                if hit.ask:
                    if not any(first.text in line and second.text in line for some in lines for line in some):          # 寫在同一句才問
                        continue
                    now = first._replace(better=Better(hit.code, self._names[hit.code], f"{first.text}＋{second.text}", (second.code,) if hit.drops else ()))
                    places[_key(now)] = places.get(_key(first), [])
                    found[found.index(first)] = now
                    continue
                at = found.index(first)
                now = first._replace(code=hit.code, name=self._names.get(hit.code, first.name), text=f"{first.text}＋{second.text}", better=None)
                near, more = places.get(_key(first), []), places.get(_key(second), [])
                places[_key(now)] = [[*near[0], *more[0]]] if len(near) == len(more) == 1 and hit.drops else near
                found[at] = now
                if hit.drops:
                    found.remove(second)
                if hit.also and hit.also not in {one.code for one in found}:
                    finer = next((each for each in first.better.also if each[0][:3] == hit.also[:3] and each[0] != hit.also), None) if first.better else None       # 「dementia with psychosis」：建議移到失智那一列
                    found[found.index(second)] = kept = second._replace(code=hit.also, name=self._names[hit.also], better=Better(*finer, first.better.because) if finer and first.better else None)
                    places[_key(kept)] = places.get(_key(second), [])
        return found

    @staticmethod
    def _sure(near: Sequence[Sequence[_Near]] | None) -> bool:
        """這個病名至少有一處是直接寫的，不是「sono for …」「r/o …」。找不到寫在哪裡的不擋。"""
        return not near or any(piece.sure for some in near for piece in some if piece.own)

    @staticmethod
    def _apart(one: Sequence[Sequence[_Near]] | None, two: Sequence[Sequence[_Near]] | None) -> bool:
        """一個寫右邊、一個寫左邊。"""
        sides = [{word for near in some or () for piece in near if piece.own for word in piece.words} & SIDES for some in (one, two)]
        return bool(sides[0]) and bool(sides[1]) and not sides[0] & sides[1] and "bilateral" not in sides[0] | sides[1]

    @staticmethod
    def _once(found: Sequence[Finding], have: Sequence[str], loose: set[Key]) -> list[Finding]:
        """同一件事已經有更明確的代碼：籠統的那一個列出來，不先勾。"""
        codes = [*have, *(one.code for one in found if not one.spare and not one.unsure and _key(one) not in loose)]
        return [one._replace(spare=True) if not one.spare and not one.unsure and partners.repeats(one.code, codes) else one for one in found]

    def _advised(self, one: Finding, found: Sequence[Finding], places: Mapping[Key, list[list[_Near]]], lines: Sequence[Sequence[str]]) -> Finding:
        """加上「建議改成…」；和病歷相反的改成列出來。"""
        near = places.get(_key(one)) or []
        written = one.text.split("＋")[0]
        beside = [other for other in found if other is not one and not other.spare and not other.unsure and self._sure(places.get(_key(other))) and self._with(written, other.text.split("＋")[0], lines)]
        advice = one.better or self._with_another(one.code, written, near, beside, places)
        if advice is None and not (specialty._SKIN.match(one.code) and one.code[0] != "H") and (hit := _agreed([self._closest(one.code, written, some) for some in near])):
            advice = Better(hit[0].code, hit[0].name, " ".join(hit[1].split())[:60])
        if advice is not None and advice.code[:3] == one.code[:3] and self._vaguer(advice.code, one.code):
            advice = None                                       # 「M35.01 → M35.00」：不能越改越籠統
        there = {each.code for each in found if not each.spare}
        if advice is not None and (advice.code in there if advice.code != one.code else {code for code, _name in advice.also} <= there):
            advice = None
        clash = next(filter(None, (self._clash(one.code, some, [self._meant(other) for other in beside]) for some in near)), "") or (self._outgrown(one.code, advice) if advice else "")
        if clash in SIDES and any(other is not one and other.code[:3] == one.code[:3] and other.code != one.code and not other.spare and not other.unsure and written in other.text for other in found):
            clash = ""                                              # 「OS: PDR with VH；OD: stable PDR」：兩眼各一個，不是寫錯邊
        if clash == "macularedema" and any(other.code[:6] == one.code[:6] and other.code[6:7] == "1" and other.code[-1] != one.code[-1] and not other.spare for other in found):
            clash = ""                                              # 「PDR ou, DME os」：有水腫的是另一眼
        if clash and not specialty._SKIN.match(one.code):
            one = one._replace(spare=True, against=clash) if one.code[0] != "C" or not clash.startswith("stage") else one        # 淋巴瘤的代碼寫的是 grade，不是期別
        return one._replace(better=advice)

    def _vaguer(self, new: str, old: str) -> bool:
        base, more = self._of(old), self._of(new)
        return base is not None and more is not None and more.vague > base.vague

    def _meant(self, one: Finding) -> frozenset[str]:
        """這個病的官方名稱和病歷寫法用到的字。"""
        row = self._of(one.code)
        return _bag(one.text) | (row.core if row else frozenset())

    def _with_another(self, code: str, written: str, near: Sequence[Sequence[_Near]], beside: Sequence[Finding], places: Mapping[Key, list[list[_Near]]]) -> Better | None:
        """和寫在一起的另一個病合成的代碼（A with B）。"""
        advice = None
        for other in beside:
            around = places.get(_key(other)) or [[]]
            hit = _agreed([self._closest(code, written, [*some, *around[0]] if len(around) == 1 else some, self._meant(other)) for some in near])
            theirs = self._of(other.code)
            if hit and hit[0].code != other.code and (theirs.core if theirs else self._meant(other)) - SIDES <= hit[0].whole:
                advice = Better(hit[0].code, hit[0].name, f"{written}＋{other.text}", () if partners.goes_with(hit[0].code, other.code) else (other.code,))
        return advice

    def _outgrown(self, code: str, advice: Better) -> str:
        """名稱寫「無併發症」「穩定」，建議的卻是有併發症的：病歷寫的字。只是血糖控制不好的照舊先勾。"""
        base, new = self._of(code), self._of(advice.code)
        if base is None or new is None or "hyperglycemia" in new.whole:
            return ""
        plain = any("complication" in lack for lack in base.lacks) and not any("complication" in lack for lack in new.lacks)
        return advice.because if plain or "stable" in base.whole - base.core - new.whole else ""

    @staticmethod
    def _with(one: str, two: str, lines: Sequence[Sequence[str]]) -> bool:
        """兩個病名寫在同一句，中間只隔著標點、with、and。"""
        for line in (line for some in lines for line in some):
            a, b = line.find(one), line.find(two)
            if a >= 0 and b >= 0 and a != b:
                low, high = (a + len(one), b) if a < b else (b + len(two), a)
                if low <= high and _TOGETHER.fullmatch(line[low:high]):
                    return True
        return False

    @staticmethod
    def in_order(found: Sequence[Finding]) -> list[Finding]:
        """官方規定病因在前的兩個代碼：病因移到表現的前面，其他不動。"""
        rows = list(found)
        for late in list(rows):
            early = [one for one in rows[rows.index(late) + 1:] if not one.spare and not late.spare and partners.first(one.code, late.code)]
            for one in early:
                rows.remove(one)
                rows.insert(rows.index(late), one)
        return rows


def _piece(piece: str, name: str, code: str) -> _Near:
    """一小段文字：確定有的字、寫著沒有的字。"""
    text = piece
    for pattern, new in (*(_EYES if _EYE.match(code) else ()), *(_EARS if re.match("H[6-9]", code) else ()), *(_LOBES if code[0] in "JC" else ()), *(_BOWEL if code[:3] in ("K57", "K50") else ()), *(_HILUM if code[:3] == "C34" else ()), *_NOTE):
        text = pattern.sub(new, text)
    for pattern, new in _SHORT_SIDES:
        text = pattern.sub(new, text)
    text = narrow._CHINESE_GRADE.sub(lambda m: f" stage{narrow._NUMBER.get(m[1], m[1])} ", text)
    text = change(narrow._CHINESE, text)
    if code[:2] == "E1":
        text = _SUGAR.sub(" hyperglycemia ", text)
    if code[:3] == "M81":
        text = _COLLAPSED.sub(" with current pathological fracture vertebra ", text)
    if code[:3] == "N40":
        text = _VOIDING.sub(" with lower urinary tract symptoms ", text)
    if code[:3] in ("G40", "G43", "G44"):
        text = _STUBBORN.sub(" intractable ", text)
    own = bool(name)
    if own and (m := _NO.search(name)):                                 # 病名自己寫「without dysplasia」
        no, name_said = _bag(name[m.end():]), name[:m.start()]
        rest = _piece(piece.replace(name, name_said, 1), name_said, code) if name_said.strip() else _Near(True, "", (), frozenset())
        return rest._replace(own=True, no=rest.no | no)
    if _GONE.search(piece.replace(name, " ") if own else piece):
        return _Near(own, "", _split(name), frozenset(), False)
    no = frozenset[str]()
    maybe, never = _MAYBE.search(text), _NO.search(text)
    if never and (maybe is None or never.start() < maybe.start()):
        no = _bag(text[never.end():])
    stop = min((m.start() for m in (maybe, never) if m), default=len(text))
    said = text[:stop]
    at = said.lower().find(name.lower()) if own else 0
    if own and at < 0 and stop < len(text):                             # 「s/p op for …」後面才是病名：前後都不能算
        return _Near(own, "", _split(name), no, False)
    return _Near(own, piece.replace(name, " ", 1).strip(" -/") if stop == len(text) else said.replace(name, " ", 1).strip(" -/"), _split(said), no)
