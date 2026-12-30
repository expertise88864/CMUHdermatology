"""讀完以後的最後一步（有勾皮膚科時不走這裡）：

0. `_exact`：處置欄整行就是官方名稱（貼上健保名稱）：就是那個代碼，不用再猜。
1. `_finer`：代碼說「未明示」，同一類官方名稱多出來的字在病歷別的地方確定有寫、而且只有一個代碼符合：換成那一個。
2. `Sure`：每一個先勾的都算一個「可能不對」的分數，超過門檻的只列出來、不先勾，請醫師自己點。
   分數只看病歷文字和讀出來的結果，不看科別。權重是用編的考題學的（每份考卷用當時的程式重讀）。
"""
from __future__ import annotations

import array
import hashlib
import math
import re
import unicodedata
import zlib
from bisect import bisect_left
from collections.abc import Callable, Iterable, Sequence
from typing import TYPE_CHECKING, NamedTuple

from . import better, specialty, wordings
from .book import Book
from .quick import rule

if TYPE_CHECKING:
    from .notes import Finding, Reading

#: 清單上的說明
ASK = "不確定，請確認"

# ── 處置欄哪幾行是診斷、哪幾行是醫囑 ──
_ORDER = rule(r"\s*(?:->|→|=>|>|[-–•*]\s|p\s*[:：]|plan\b|tx\b|rx\b|order|suggest|keep|start|add\b|stop|hold|refer|arrange|check|consider|consult|f/?u\b|rtc\b|return|recheck|repeat|observe|watch|continue|cont\b|change|switch|schedule|book|educat|advi[sc]e|admi(?:t|ssion)|wound care|"
                    r"dressing|remov|sutur|irrigat|debride|I&D|excision|biops|安排|建議|衛教|追蹤|轉|排|預約|觀察|續|繼續|回診|開立|抽血|驗|停|加|改|調|注意|若|勿|避免|留意|術前|術後|拆線|清創|換藥|每|一週後|兩週|一個月|多喝|冰敷|熱敷|告知|說明|防曬|塗氟|戒)", re.I)
_DOSE = rule(r"\d\s*(?:mg|mcg|ug|ml|g|iu|u|%|#|gtt)\b|\b(?:qd|bid|tid|qid|hs|prn|qod|qw|q\d+[hdwm]|po|im|iv|sc|rtc|lib)\b|\d#|\b(?:oint|cream|gel|tab|cap|syrup|susp|lotion|wks?|months?|weeks?)\b", re.I)
_NUMBER = rule(r"\s*(?:\d{1,2}[.)、]|#|\(\d\)|a\s*[:：]|imp|dx|diag|assess|診斷|評估)", re.I)
_PLAN, _PLAN_HERE = rule(r"\s*(?:p|plan|tx)\b", re.I), rule(r"\s*(?:p|plan|tx|rx)\s*(?:[:：]|$)", re.I)
_LABEL = rule(r"\s*(?:(?:\d{1,2}[.)、]|#\s?\d*|\(\d\)|[-*•])\s*)?(?:(?:a|imp(?:ression)?|dx|diagnosis|assessment|診斷|評估)\s*[:：])?\s*", re.I)
_CUT = rule(r"[\n;；。,，]|(?<=[A-Za-z一-鿿)])\.(?=\s|$)")
_SENTENCE = rule(r"[;；。\n]|(?<=\D)\.(?=\s)")

# ── 分數用的字 ──
_PAST = rule(r"\bs/p\b|status post|post[- ]?op|\bold\b|\bprevious|\bhx\b|history|\bNED\b|no (?:evidence|recurr|bcr)|recurrence|術後|曾|之前|以前|拆線|stitch|suture|healed|remission|resolved|拔除|切除|已", re.I)
_FOLLOW = rule(r"\bs/p\b|post[- ]?op|\bPOD\b|healing|healed|術後|回診|拆線|癒合|換藥|\bweeks?\b|\bwks?\b|follow|f/u|週前|追蹤|remove|ROS\b", re.I)
_FUTURE = rule(r"vaccin|疫苗|prevent|avoid|避免|預防|risk|watch|observe|留意|注意|if\b|若|再|screen|篩檢|r/o|check|轉介|refer|consult|排除|改|for\b.{0,60}\b(?:next|later)|延後|先看|後再|as needed|worry|擔心|due to|caused by|d/t|\(|because|\bpre-?op", re.I)
_TREATED = rule(r"\bs/p\b|NED|no (?:evid|recur|bcr)|remission|術後|切除|excision", re.I)
_SIDE = rule(r"\b(?:right|left|bil|bilateral|r't|l't|rt|lt|ou|od|os|[rl])\b|左|右|雙|兩側", re.I)
_LATIN = rule(r"[a-z][a-z\-']{2,}|[一-鿿]+")
_COMMON = frozenset("the and with without for from due not status post left right bilateral both upper lower side this that was were has have had old new now more less mild moderate severe noted since after before under over patient stable control controlled disease disorder syndrome dx imp".split())

#: 病歷的寫法 → 官方名稱的字
_SAYS = tuple((rule(pattern, re.I), frozenset(better._split(new))) for pattern, new in (
    (r"(?-i:\b(?:R|[Rr]'?t|R'T)\b|(?<!\d)(?<!\d )(?<!mg )\bOD\b)|右", "right"), (r"(?-i:\b(?:L|[Ll]'?t|L'T)\b|\bOS\b)|左", "left"), (r"\bOU\b|\bbil(?:at\w*)?\b|雙側|兩側|兩眼|雙眼|雙耳|兩邊", "bilateral"),
    (r"牙本質|dentin\w*", "dentin"), (r"露髓|pulp exposure|into pulp|to pulp", "pulp"), (r"咬合面|occlusal|\bO\b(?= caries|[:：])|pit (?:and|&) fissure", "pit fissure"), (r"proximal|mesial|distal|smooth surface|鄰接面|頰側|cervical", "smooth"),
    (r"慢性", "chronic"), (r"急性", "acute"), (r"復發|反覆", "recurrent"), (r"輕度", "mild"), (r"中度", "moderate"), (r"重度|嚴重", "severe"), (r"躁動|激躁|agitat\w*", "agitation"),
    (r"脂肪層|皮下脂肪|\bfat\b", "fat layer exposed"), (r"骨頭外露|bone exposed", "bone"), (r"足踝|腳踝|malleol\w*|ankle", "ankle"), (r"小腿|calf", "calf"), (r"乾性角結膜炎|keratoconjunctivitis|\bKCS\b", "keratoconjunctivitis"),
    (r"飲食控制|diet[- ]control\w*|\bdiet\b", "diet"), (r"insulin|胰島素", "insulin"), (r"放療|放射|radiation|(?-i:\bRT\b)|CCRT", "radiation"), (r"化療|chemo\w*", "chemotherapy"), (r"藥物|medication|drug", "drugs"), (r"素食|吃素|vegetarian|dietary", "dietary"), (r"蛀牙|齲齒|caries", "caries"),
    (r"尿道炎|urethritis", "urethritis"), (r"鼻(?!塞|水)|\bnasal\b|\bnose\b", "nose"), (r"壞疽|發黑|gangrene", "gangrene"), (r"外上|\bUOQ\b|upper[- ]outer", "upper outer quadrant"), (r"坐骨神經痛|sciatica", "sciatica"), (r"香菸|cigarettes?|smok\w*|抽菸|\bppd\b", "cigarettes"),
))
#: 感染症後面加的那一個菌：跟著感染症走，不另外算
_GERM = rule("B9[5-7]")
_NEVER_WRITTEN = frozenset("surface penetrating nature current unilateral".split())
_MEASURED = rule(r"\d\.\d")


#: 整句都不是確定的：「Likely old infarction with hemiplegia」「If fever or rash develops」「family history of …」
_NOT_SURE = rule(r"(?:likely|probabl[ey]|possibl[ey]|suspect(?:ed)?|susp\.?|r/o|rule out|ddx?\b(?!\s*:\s*\d)|family history|FH\b|疑似?|懷疑|家族史|若|如果|萬一|if\b[^\n;；。]{0,120}\b(?:develops?|occurs?|persists?|worsens?|recurs?|come back|return)\b)", re.I)
_ENDS_NO = rule(r"[^()（）,，]{0,30}(?:[(（]\s*[-−–]\s*[)）]|:\s*denied)\s*", re.I)


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).lower().strip()


#: 名稱只比字，標點、空格不管；太短的（「白斑症」「高血壓」）各科意思不同，仍照一般規則讀
_NOT_LETTER = rule(r"[\W_]+")
_ITS_NUMBER = rule(r"\s*(?:(?:\d{1,2}[.)、]|#\s?\d{0,2}|\(\d{1,2}\)|[-*•])\s*)?(?:(?:a|imp(?:ression)?|dx|diagnosis|assessment|診斷|評估)\s*[:：]\s*)?(?:\d{1,2}[.)、]\s*)?", re.I)

_DIAGNOSES = rule(r"(?:a|a/p|imp(?:ression)?|dx|diagnos[ei]s|assessment|診斷|評估)\s*[:：]\s*$", re.I)
#: 「acute anal fissure?」「… (-)」：不是只寫名稱
_MARKED = rule(r"[?？]|[(（]\s*[-−–+±]")


def _same_name(text: str) -> int:
    """名稱的號碼；太短的是 0。"""
    plain = _NOT_LETTER.sub("", unicodedata.normalize("NFKC", text).lower())
    if len(plain) < 7 or plain.isascii() and len(text.split()) < 3:
        return 0
    return int.from_bytes(hashlib.blake2b(plain.encode(), digest_size=8).digest(), "little")


class Line(NamedTuple):
    text: str
    number: int
    order: bool


def lines(plan: str) -> list[Line]:
    """處置欄的每一行：是診斷還是醫囑。"""
    done: list[Line] = []
    ordering = False
    for n, line in enumerate(one for one in plan.split("\n") if one.strip()):
        numbered = bool(_NUMBER.match(line)) and not _PLAN_HERE.match(line)
        order = bool(_ORDER.match(line)) or bool(_DOSE.search(line)) and not numbered
        if _PLAN_HERE.match(line):
            ordering = order = True
        if not n and not _PLAN.match(line) or numbered and not ordering and not _DOSE.search(line):
            order = False
        order = order or ordering and not numbered
        ordering = ordering or order and not numbered
        done.append(Line(line, n, order))
    return done


#: 分數：每個訊號出現時加多少（邏輯迴歸）；`BASE` 是什麼都沒有時的起點
WEIGHTS: dict[str, float] = {"R": -0.49, "Z": -0.13, "abbr": 0.17, "at_diag": -0.47, "at_hist": 0.23, "at_none": -0.6, "at_order": 0.41, "at_sign": 0.26, "better": 1.04, "dm": 0.49, "first_line": -0.37, "future_before": 0.92, "future_seg": -0.11, "head": -0.12, "inj": 0.4, "injA_follow": 0.97, "injD": -0.28, "inside": -0.12, "many": 0.24, "mid": 0.74, "n": 0.27, "neo": -0.16, "neo_past": 0.32, "other_spec": 1.04, "paren": 0.69, "past_near": 0.54, "rest": 0.89, "rest_vague": 0.25, "same3": 0.14, "same_seg": 0.13, "short_cn": 0.89, "sib_words": 1.2, "spread": -0.47, "uns_side": 0.98, "vague": 1.91}
BASE = -3.61
LIMIT = 0.5
#: 「SLE, no major organ involvement」：說明不是比較重的那一種，不是不確定
_NO_SPREAD = rule(r"[,，]?\s*\b(?:no|without|w/o)\s+(?:major |other |internal )*organ involvement\b", re.I)


class Sure:
    """`_names`：每一類（代碼前三碼）的英文名稱，壓縮著放，用到哪一類才打開。"""

    def __init__(self, book: Book, again: better.Again) -> None:
        self._again = again
        family: dict[str, list[str]] = {}
        for code, english, chinese in zip(book.codes, book.english, book.chinese, strict=True):
            family.setdefault(code[:3], []).append(f"{code}\t{english.lower()}\t{chinese}")
        named: dict[int, int] = {}
        for n, code in enumerate(book.codes):
            if code[0] in "ABCDEFGHIJKLMNOPQRSTUZ":                                 # 外因碼不從病名來
                for name in (book.chinese[n], book.english[n]):
                    if key := _same_name(name):
                        named[key] = n if named.get(key, n) == n else -1         # 兩個代碼同名：不能用
        self._keys = array.array("Q", sorted(key for key, n in named.items() if n >= 0))
        self._which = array.array("I", (named[key] for key in self._keys))
        self._codes = zlib.compress("\n".join(book.codes).encode())
        self._names = {start: zlib.compress("\n".join(rows).encode()) for start, rows in family.items()}

    def _exact(self, reading: Reading, plan: str, alone: Callable[[str], Reading]) -> tuple[Reading, set[str]]:
        """整行就是官方名稱的：換掉（或補上）這一行讀出來的。回傳新的結果和這些代碼。"""
        found, sure, aside = list(reading.found), set[str](), False
        for line in plan.split("\n"):
            said = line[_ITS_NUMBER.match(line).end():].strip()         # type: ignore[union-attr]
            if not said or line.rstrip().endswith((":", "：")):          # 「DDx:」「Past history:」下面的不是這一次的診斷
                aside = bool(said) and not _DIAGNOSES.match(said)
                continue
            key = _same_name(said) if 6 < len(said) < 260 and not aside and not _MARKED.search(said) else 0
            at = bisect_left(self._keys, key) if key else len(self._keys)
            if at == len(self._keys) or self._keys[at] != key:
                continue
            code = zlib.decompress(self._codes).decode().split("\n")[self._which[at]]
            sure.add(code)
            read = {one.code for one in alone(said).found if not one.spare and not one.unsure}
            if read == {code}:                                          # 照一般規則就讀對：和別行合成的（高血壓＋腎病）不動
                continue
            wrong, name = read - {code}, self._family(code, 2)[code]
            here = [n for n, one in enumerate(found) if one.code in wrong and not one.spare and not one.unsure]
            if any(one.code == code and not one.spare for one in found):
                found = [one for n, one in enumerate(found) if n not in here]
            elif here:
                found[here[0]] = found[here[0]]._replace(code=code, name=name, better=None, finer=None, plain=None)
                found = [one for n, one in enumerate(found) if n not in here[1:]]
            elif spare := [n for n, one in enumerate(found) if one.code == code]:
                found[spare[0]] = found[spare[0]]._replace(spare=False, unsure=False)
            elif not wrong:
                from .notes import Finding
                here_at = plan.find(line)                           # 照病歷的順序放
                place = next((n for n, one in enumerate(found) if one.text and plan.find(one.text) > here_at), len(found))
                found.insert(place, Finding(code, name, said, False, problem=1 + max((one.problem for one in found), default=0)))
        return (reading._replace(found=found), sure) if sure else (reading, sure)

    def _family(self, code: str, column: int = 1) -> dict[str, str]:
        packed = self._names.get(code[:3])
        return {code: name[column - 1] for code, *name in (row.split("\t") for row in zlib.decompress(packed).decode().split("\n"))} if packed else {}

    # ── 一、用病歷別的地方補細 ──
    @staticmethod
    def _said(text: str, code: str) -> frozenset[str]:
        if better._GONE.search(text):
            return frozenset()
        text = wordings.BILIRUBIN.sub("bilirubin", text)
        said = text[:min((m.start() for m in (better._MAYBE.search(text), better._NO.search(text)) if m), default=len(text))]
        return frozenset(better._piece(text, "", code).words).union(*(new for pattern, new in _SAYS if pattern.search(said)))

    def _finer(self, code: str, written: str, plan: Sequence[Line], fields: Sequence[str]) -> better._Row | None:
        base = self._again._of(code)
        if base is None or not base.vague:
            return None
        diagnoses, word = [one.text for one in plan if not one.order], _plain(written)
        own = [part for line in diagnoses for part in re.split(r"[;；。\n]", line) if word in _plain(part)] or [part for field in fields for part in re.split(r"[;；。\n]", field) if word in _plain(part)][:1]
        rows = self._again._family(code[:3])
        says = frozenset[str]().union(*(row.whole for row in rows.values())) - better._STOP - better._LOOSE

        def said_of_it(part: str) -> frozenset[str]:
            """這一小段確定有的字；說的是別的部位時（「right femoral shaft」和肺癌），左右不算。"""
            said = self._said(part, code)
            if said & better.SIDES and word not in _plain(part):
                others = {one for one in better._piece(part, "", code).words if one not in better._STOP and one not in better._LOOSE and not one.isdigit()}
                written = {one for one in part if one >= "一" and one not in "左右側邊雙兩的"}
                if others and not others & says or written and not others and not any(one in base.name for one in written):
                    return said - better.SIDES
            return said
        near = frozenset[str]().union(*(said_of_it(part) for line in own for part in re.split("[,，]", line)))
        far, about = set[str](), set[str]()
        sides: set[str] = set()
        for part in (part for text in (*diagnoses, fields[1], fields[0]) for part in _CUT.split(text) if part.strip()):
            said = said_of_it(part)
            sides |= said & better.SIDES
            if _MEASURED.search(part):                              # 「3.5 cm」裡的數字
                said &= better.SIDES | better._LOOSE
            if said & base.core - better.SIDES - better._LOOSE:
                about |= said
            far |= said if said & base.core - better.SIDES - better._LOOSE else said - better._LOOSE       # 「mild」說的不一定是這個病
        side = near & better.SIDES if len(near & better.SIDES) == 1 else sides if len(sides) == 1 and not near & better.SIDES else frozenset()
        have = (near | far) - better.SIDES | side
        for group in better._ONE_OF:
            if len(have & group) > 1:
                have -= group - (near & group if len(near & group) == 1 else frozenset())
        mine = have & (near | about)                                # 說這個病的那幾段寫的：併發症只能看這裡
        without = frozenset[str]().union(*base.lacks) if code[:3] not in ("I11", "I13") else frozenset[str]()       # 高血壓加上心衰竭，寫在哪一行都算有關
        fits = []
        for row in rows.values():
            if row.code == code or row.other and not base.other or row.vague > base.vague or row.vague == base.vague and not (base.lacks and len(row.lacks) < len(base.lacks)) or base.core - better._STOP - row.whole:
                continue
            need = row.bare - base.bare - better._STOP - _NEVER_WRITTEN
            if need and need <= (mine if row.vague == base.vague else have) and need & without <= mine and not all(one.isdigit() or one == "loss" and code[:3] != "K08" for one in need):
                fits.append((len(need), row, need))
        if not fits:
            return None
        most = max(count for count, _row, _need in fits)
        best = [(new, need) for count, new, need in fits if count == most]
        return best[0][0] if len(best) == 1 and all(need <= best[0][1] for _count, _row, need in fits) else None

    # ── 二、有多大的可能不對 ──
    def signs(self, reading: Reading, fields: Sequence[str], plan: Sequence[Line]) -> Iterable[tuple[Finding, dict[str, float]]]:
        """每個先勾的有哪些訊號。"""
        found = [one for one in reading.found if not one.spare][:5]
        listed = [one.code for one in (*reading.found, *reading.doubtful)]
        parts = [(_plain(part), line) for line in plan for part in _SENTENCE.split(line.text) if part.strip()]
        whole = " ".join(map(_plain, fields))
        names = sorted({said for one in (*reading.found, *reading.doubtful, *reading.denied) if len(said := _plain(one.text)) > 1}, key=lambda said: (-len(said), said))
        for n, one in enumerate(found):
            code, word, family = one.code, _plain(one.text), self._family(one.code)
            name = family.get(code, "")
            at = [(text, line) for text, line in parts if word and word in text]
            where, text, line = next((("diag", text, line) for text, line in at if not line.order), ("order", *at[0]) if at else ("", "", None))
            for named, field in (("hist", fields[0]), ("sign", fields[1])):
                if not where and word and word in _plain(field):
                    where, text = named, next((said for part in _CUT.split(field) if word in (said := _plain(part))), _plain(field))
            body = _LABEL.sub("", text, count=1)
            start = body.find(word) if word else -1
            before = body[:max(start, 0)]
            known = set(re.findall(r"[a-z]{4,}", name))
            vague = bool(re.search(r"unspecified|\bnos\b|other specified", name))
            left = body.replace(word, " ") if word else body
            for other in names:                                     # 別的病名的字已經用到了
                left = left.replace(other, " ") if other != word else left
            rest = [said for said in _LATIN.findall(left) if said not in _COMMON]
            siblings = {said for other in family.values() for said in re.findall(r"[a-z]{4,}", other)} - known - _COMMON if vague and rest else set()
            #: 中文的字看代碼的中文名稱裡有沒有：「腳踝」和「左側踝部」
            unused = min(6, sum(said not in known if said.isascii() else sum(each in one.name for each in said) * 2 < len(said) for said in rest)) / 3
            others = [_plain(other.text) for other in found[:n] if other.text]
            yield one, {name: float(value) for name, value in {
                f"at_{where or 'none'}": True, "first_line": where == "diag" and line is not None and not line.number, "head": where == "diag" and start == 0, "mid": where in ("diag", "order") and start > 0,
                "past_near": bool(_PAST.search(text)), "future_before": bool(_FUTURE.search(before)), "paren": before.count("(") > before.count(")"), "future_seg": where != "diag" and bool(_FUTURE.search(text)),
                "vague": vague, "other_spec": not vague and bool(re.search(r"\bother\b", name)), "sib_words": min(3, sum(said in siblings for said in rest)), "rest": unused, "rest_vague": vague * unused,
                "abbr": len(word) <= 4 and word.isascii(), "short_cn": not word.isascii() and len(word) <= 2,
                "Z": code[0] == "Z", "R": code[0] == "R", "inj": code[0] in "ST", "neo": code[0] == "C" or code[:2] in ("D0", "D3", "D4"), "dm": code[:3] in ("E10", "E11", "E13"),
                "injA_follow": code[0] in "STM" and code.endswith("A") and bool(_FOLLOW.search(whole)), "injD": code[0] in "STM" and len(code) == 8 and code[-1] != "A", "neo_past": code[0] == "C" and bool(_TREATED.search(whole)),
                "uns_side": "unspecified" in name and name.replace("unspecified", "right") in family.values() and bool(_SIDE.search(whole)), "same3": any(other != code and other[:3] == code[:3] for other in listed), "n": n / 3, "spread": code[0] == "C" and any(re.match("C7[789]", other) for other in listed if other != code), "many": len(found) >= 4, "only": len(found) == 1,
                "inside": bool(word) and any(word in _plain(other.text) and word != _plain(other.text) for other in reading.found), "same_seg": any(said != word and said in text for said in others), "better": bool(one.better),
            }.items() if value}

    @staticmethod
    def _only_asked(one: Finding, sentences: Sequence[str]) -> bool:
        """寫到這個病的每一句都不是確定的（後面的步驟自己組出來的代碼，可能沒看到句首的「likely」）。"""
        words = [_plain(part) for part in one.text.split("＋") if part.strip()]
        for word in words:
            said = [text for text in sentences if word in text]
            if said and all(_NOT_SURE.match(_LABEL.sub("", text, count=1)) or _ENDS_NO.fullmatch(text, text.rfind(word) + len(word)) for text in said):
                return True
        return False

    def __call__(self, reading: Reading, fields: Sequence[str], ticked: Sequence[str], whole: str, alone: Callable[[str], Reading]) -> Reading:
        fields = [_NO_SPREAD.sub("", field) for field in fields]
        plan = lines(fields[2])
        exact = set[str]()
        if better.DIRECT:
            reading, exact = self._exact(reading, whole, alone)
        sentences = [_plain(part) for field in fields for part in _SENTENCE.split(field) if part.strip()]
        reading = reading._replace(found=[one._replace(spare=True, against=ASK) if not one.spare and not one.unsure and self._only_asked(one, sentences) else one for one in reading.found])
        if better.DIRECT:
            codes = {one.code for one in reading.found}
            found: list[Finding] = []
            for one in reading.found:
                new = None if one.spare or one.unsure or one.code in exact else self._finer(one.code, one.text, plan, fields)
                if new and new.code not in codes:
                    codes.add(new.code)
                    one = one._replace(code=new.code, name=new.name, better=None)
                found.append(one)
            reading = reading._replace(found=found)
        if specialty.EMERGENCY in ticked:        # 急診先勾的本來就很準，用了只會少勾
            return reading
        low = [one for one, signs in self.signs(reading, fields, plan) if one.code not in exact and not _GERM.match(one.code) and 1 / (1 + math.exp(-BASE - sum(WEIGHTS.get(name, 0.0) * value for name, value in signs.items()))) > LIMIT]
        return reading._replace(found=[one._replace(spare=True, against=ASK) if any(one is each for each in low) else one for one in reading.found]) if low else reading
