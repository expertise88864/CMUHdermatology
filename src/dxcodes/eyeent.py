"""眼科、耳鼻喉、牙科的診斷：哪一眼、哪一耳、上下眼瞼，和寫在病名裡的分期、種類（青光眼第幾期、糖尿病視網膜病變合併黃斑部水腫）。

  * 病名在 `eyeent_names.py`；這裡只決定「未明示」的那個代碼要換成哪一個。左右的代碼從官方名稱自動對出來，不列表。
  * 雙側沒有自己的代碼時（瞼緣炎、角膜擦傷），兩眼各一個。
  * 分期、嚴重度、黃斑部水腫：只有緊接著病名寫、是病名的一部分時才用；寫在別處的不拿來改代碼。
  * OD、OS、OU 是眼睛；AD、AS、AU 只有同一句說的是耳朵的病時才是耳朵（AD 平常是異位性皮膚炎）。
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import NamedTuple

from . import tumours
from .book import Book

RIGHT, LEFT, BOTH = 1, 2, 3
EYE, EAR, LID, OTHER = "眼", "耳", "瞼", "他"
_OURS = re.compile(r"H(?!62|67|75|94)|S05|T15|T16|M26\.6|K05\.[23]|J38\.0")
#: 官方名稱沒有照「未明示、右、左、雙側」排的
_ODD = {"J38.00": ("J38.01", "J38.01", "J38.02"), "H90.5": ("H90.41", "H90.42", "H90.3"), "H90.2": ("H90.11", "H90.12", "H90.0"),
        "H90.8": ("H90.71", "H90.72", "H90.6"), "K05.30": ("", "", ""), "K05.20": ("", "", "")}
_SIDE_ONLY = frozenset("unspecified right left bilateral both eye eyes ear side of stage the".split())
#: 只說了是哪一類的病（「H40.9 青光眼」）：和同一類說得清楚的不算兩個病
_VAGUE = re.compile(r"H(?:0[245]\.9|1[01368]\.9|2[056]\.9|3[05]\.9|40\.9|43\.9|46\.9|47\.9|5[0357]\.9|52\.7|6[059]\.9.|61\.9.|66\.[49].|[78]1\.9.|72\.9.|9[13]\.9.)|K0[0238]\.9|K04\.90|K05\.6|K06\.9|J0[13]\.90|J32\.9|J3[48]\.9|M26\.(?:4|9|60\d)")
_EYES_OF_DM = re.compile(r"E1[01]\.3[2-5]")
_LID_CODE = re.compile(r"H0(?:0\.[01]|1\.[01]|2\.(?:0|1|2|7|8))")

_R, _L = r"right|rt\b\.?|r't\b|(-i:R\b(?!\s*/\s*O))\.?|右", r"left|lt\b\.?|l't\b|(-i:L\b)\.?|左"
_WHOSE = r"(?:\s*-?\s*(?:eyes?|ears?|sided?)\b|[眼耳側邊])?"


def _tokens(eye: bool) -> re.Pattern[str]:
    marks = ("O\\.?D\\b\\.?", "O\\.?S\\b\\.?", "O\\.?U\\b\\.?") if eye else ("(-i:AD\\b|ad(?=\\s*(?:$|[,，;；.。)）\\n])))", "(-i:AS\\b|as(?=\\s*(?:$|[,，;；.。)）\\n])))", "(-i:AU\\b|au(?=\\s*(?:$|[,，;；.。)）\\n])))")
    right, left = ((_R + "|" + marks[0]).replace("(-i:", "(?-i:"), (_L + "|" + marks[1]).replace("(-i:", "(?-i:"))
    return re.compile(rf"(?P<both>(?:bilateral(?:ly)?|bil\b\.?|bilat\b\.?|b/l\b|both|雙|兩|{marks[2].replace('(-i:', '(?-i:')}){_WHOSE}|(?:{right}){_WHOSE}\s*(?:and|&|\+|/)\s*(?:{left}){_WHOSE})"
                      rf"|(?P<lid>(?-i:[RL][UL]L)\b)|(?P<right>(?:{right}){_WHOSE})|(?P<left>(?:{left}){_WHOSE})"
                      r"|(?P<up>upper|上)|(?P<low>lower|下)|(?P<fill>(?:eye\s?)?lids?\b|eyes?\b|ears?\b|drums?\b|sides?\b|of\b|the\b|in\b|on\b|over\b|眼[瞼皮]|眼|耳朵?|側|的)", re.I)


_TOKENS = {EYE: _tokens(True), EAR: _tokens(False)}
_TOKENS |= {LID: _TOKENS[EYE], OTHER: _TOKENS[EAR]}
_GAP = re.compile(r"(?:[\s,，、/()（）:：+&><=-]|\b(?:and|with|w/|c)\b|及|和|合併|併)*", re.I)
_CUT = re.compile(r"[,，、;；/+&()（）:：]|\b(?:and|with|w/|plus|s/p)\b|及|與|合併|併", re.I)
_JOINS = re.compile(r"\s*(?:and|&|\+|/|、|及|和|與|合併|併|with|w/)\s*", re.I)
_ADJECTIVE = re.compile(r"(?:mild|moderate|severe|acute|chronic|recurrent|early|advanced|dense|superficial|small|large|old|new|a|an)\b|[輕中重]度|[急慢]性?", re.I)
_LABEL = re.compile(r"\b(?:(?P<right>O\.?D|AD|right eye|right ear)|(?P<left>O\.?S|AS|left eye|left ear)|(?P<both>O\.?U|AU|both eyes|both ears))\s*[:：]")

_NORMAL = re.compile(r"\s*[:：]?\s*(?:(?:is|was)\s+)?(?:normal|intact|clear|WNL|ok\b|not\b|no\b|正常|沒事|無異常)", re.I)

_STAGE = tuple((re.compile(pattern, re.I), new) for pattern, new in (
    (r"(?:mild|early)(?:[- ]stage)?\b|輕度|早期", "1"), (r"moderate(?:[- ]stage)?\b|中度|中期", "2"), (r"(?:severe|advanced|end|late)(?:[- ]stage)?\b|[重嚴]重?度|晚期|末期", "3"),
    (r"indeterminate(?:[- ]stage)?\b", "4"), (r"stage\b", "")))
_EDEMA = r"(?:(?:cystoid |diabetic |clinically significant |center[- ]involv\w+ )*macular o?edema|(?-i:CI-?DME|DME|CSME|CME|ME)\b|黃斑部?(?:囊狀)?水腫)"
_VEIN = ((re.compile(rf"(?:no|without|w/o|無|沒有)\s*{_EDEMA}", re.I), "2"), (re.compile(_EDEMA, re.I), "0"), (re.compile(r"(?:retinal )?neovasculari[sz]ation|(?-i:NVD|NVE|NVI)\b|新生血管", re.I), "1"))
_DRY = ((re.compile(r"early(?: dry)?(?:[- ]stage)?\b|早期", re.I), "1"), (re.compile(r"intermediate(?: dry)?(?:[- ]stage)?\b|中期", re.I), "2"))
_WET = ((re.compile(r"inactive scar|disciform scar", re.I), "3"), (re.compile(r"inactive(?: (?:CNV|choroidal neovasculari[sz]ation))?\b", re.I), "2"),
        (re.compile(r"active(?: (?:CNV|choroidal neovasculari[sz]ation))?\b|活動性?", re.I), "1"), (re.compile(r"(?-i:CNV)\b|choroidal neovasculari[sz]ation", re.I), ""))
_GUM = ((re.compile(r"generali[sz]ed|廣泛性?|全口", re.I), "g2"), (re.compile(r"locali[sz]ed|局部性?", re.I), "g1"), (re.compile(r"(?:slight|mild)\b|輕度", re.I), "1"),
        (re.compile(r"moderate\b|中度", re.I), "2"), (re.compile(r"severe\b|重度|嚴重", re.I), "3"), (re.compile(r"(?:chronic|adult)\b|慢性", re.I), ""))
#: 哪些代碼的最後一碼是分期、種類，病歷怎麼寫
_DETAILS = tuple((re.compile(codes), table) for codes, table in (
    (r"H40\.(?:10X|1[1-4]\d|20X|22\d|[3-6]\dX)0", _STAGE), (r"H34\.8[13]\d2", _VEIN), (r"H35\.31\d0", _DRY), (r"H35\.32\d0", _WET), (r"K05\.[23]0", _GUM)))


#: （右 1、左 2、兩側 3、沒寫 0；上眼瞼 1、下眼瞼 2；第幾期）
Said = tuple[int, int, str]


class Term(NamedTuple):
    start: int
    end: int
    code: str           # 不是這裡管的病是空字串


_WHERE = frozenset(("ear", "eye", "leg", "arm", "limb", "orbit", "unspecified"))


def _skeleton(english: str) -> frozenset[str]:
    """官方名稱去掉左右之後的字。"""
    return frozenset(word.rstrip("s") for word in re.findall(r"[a-z]+", english.lower()) if word not in _SIDE_ONLY)


class Sides:
    """「未明示」的代碼 → 右、左、雙側的代碼。"""

    def __init__(self, book: Book) -> None:
        english = {book.codes[n]: book.english[n] for letter in "HJKMST" for n in book.under(letter) if _OURS.match(book.codes[n])}
        self.kinds: dict[str, str] = {}
        self._variants: dict[str, tuple[str, str, str]] = {}
        self._base: dict[str, str] = {}                     # 每一個有左右的代碼 → 它的「未明示」那一個
        for code, name in english.items():
            kind = LID if _LID_CODE.match(code) else EAR if "H6" <= code[:2] < "HA" else EYE if code[0] in "HST" and code[:3] != "T16" else EAR if code[:3] == "T16" else OTHER
            if kind == LID and code[-1] == "9" and code[:-1] + "3" in english:
                self._keep(code, kind, (code[:-1] + "3", code[:-1] + "6", ""), [code[:-1] + n for n in "12345678"])
            elif code in _ODD:
                self._keep(code, kind, _ODD[code], ())
            elif "nspecified" in name:
                skeleton = _skeleton(name)
                for at in range(4, len(code)):
                    each = [code[:at] + n + code[at + 1:] for n in "123"]
                    if code[at] in "09" and all(english.get(one) and _skeleton(english[one]) == skeleton for one in each[:2]) and "right" in english[each[0]].lower() and "left" in english[each[1]].lower():
                        both = each[2] if "ilateral" in (whole := english.get(each[2], "")) and skeleton - _WHERE == _skeleton(whole) - _WHERE else ""      # 「bilateral ears」「bilateral」：雙側那一個常少寫、多寫了部位
                        self._keep(code, kind, (each[0], each[1], both), ())
                        break
        self.codes = frozenset((*english, *(one for each in _ODD.values() for one in each if one), "H90.A11", "H90.A12", "H90.A21", "H90.A22", "H90.A31", "H90.A32"))

    def _keep(self, code: str, kind: str, variants: tuple[str, str, str], more: Iterable[str]) -> None:
        self.kinds[code], self._variants[code] = kind, variants
        self._base.update({one: code for one in (*variants, *more, code) if one and one not in self._base})

    def _coded(self, code: str, side: int, lid: int, detail: str) -> list[str]:
        """這個病、這一側、上或下眼瞼、第幾期 → 代碼。"""
        right, left, both = self._variants[code]
        found = [{0: code, RIGHT: right, LEFT: left, BOTH: both}[side] or ""]
        if side == BOTH and not both:
            found = [right, left]
        if lid and self.kinds[code] == LID and side:
            found = [code[:-1] + str(3 * (one - 1) + lid) for one in ((RIGHT, LEFT) if side == BOTH else (side,))]
        if code in ("K05.30", "K05.20"):
            found = [f"{code[:5]}{detail[1]}{detail[2:] or '9'}" if detail[:1] == "g" else code]
        elif detail:
            found = [one[:-1] + detail for one in found]
        return [one if one in self.codes else code for one in found]

    # ── 讀一句話 ──
    def read(self, clause: str, terms: Sequence[Term]) -> tuple[dict[tuple[int, int], list[Said]], set[tuple[int, int]]]:
        """（每個病名旁邊寫了哪一側、第幾期, 只是在說前一個病的細節、不另外算的病名）。"""
        part_of: set[tuple[int, int]] = set()
        kept: list[Term] = []
        for one in (each if each.code in self.kinds else each._replace(code="") for each in terms):        # 「CRVO with macular edema」是一個病
            if kept and (table := _details(kept[-1].code)) and any(each.fullmatch(clause[one.start:one.end]) for each, _new in table) and _only(clause[kept[-1].end:one.start], self.kinds[kept[-1].code], table):
                part_of.add((one.start, one.end))
            else:
                kept.append(one)
        first = next((n for n, one in enumerate(kept) if one.code), None)
        if first is None:
            return {}, part_of
        kind = self.kinds[kept[first].code]
        leading = bool(self._run(clause[_last_cut(clause, 0, kept[0].start):kept[0].start], kind, ())[0])       # 左右寫在病名前面的寫法
        said = [self._near(clause, kept, n, leading) if one.code else [] for n, one in enumerate(kept)]
        for order in (range(len(kept) - 2, -1, -1), range(1, len(kept))):       # 「myopia and astigmatism, OU」：兩個都是
            for n in order:
                other = n + 1 if order.step < 0 else n - 1
                between = clause[kept[min(n, other)].end:kept[max(n, other)].start]
                if kept[n].code and kept[other].code and not any(side for side, _lid, _detail in said[n]) and _JOINS.fullmatch(between):
                    sides = [(side, lid, "") for side, lid, _detail in said[other] if side]
                    said[n] = [(side, lid, next((d for _s, _l, d in said[n]), "")) for side, lid, _detail in sides] or said[n]
        return {(one.start, one.end): each for one, each in zip(kept, said, strict=True) if one.code}, part_of

    def coded(self, code: str, said: Sequence[Said]) -> list[str]:
        sides = {side: detail for side, _lid, detail in said}
        if {RIGHT, LEFT} <= sides.keys() and sides[RIGHT] == sides[LEFT] and not any(lid for _side, lid, _detail in said):
            said = [(BOTH, 0, sides[RIGHT])]
        return list(dict.fromkeys(one for side, lid, detail in said or [(0, 0, "")] for one in self._coded(code, side, lid, detail)))

    def _near(self, clause: str, terms: Sequence[Term], n: int, leading: bool) -> list[Said]:
        """說的是這個病的左右、分期：緊接在後面的、緊接在前面的、「OD: …」、隔一小段單獨寫的「, OS」。"""
        start, end, code = terms[n]
        kind, table = self.kinds[code], _details(code)
        before = clause[_last_cut(clause, terms[n - 1].end if n else 0, start):start]
        touching = n > 0 and before == clause[terms[n - 1].end:start]
        ahead, _until = self._run(before, kind, table, True) if not touching or leading else ([], 0)
        stop = terms[n + 1].start if n + 1 < len(terms) else len(clause)
        if before.rstrip()[-1:] in tuple(",，") and self._run(before, kind, table)[1] < len(before.rstrip()):       # 「PM L, ptosis」：L 說的是別的
            ahead = []
        behind, until = self._run(clause[end:stop], kind, table)
        if behind and _NORMAL.match(clause, end + until):               # 「SNHL, right, left ear normal」
            behind = behind[:-1]
        if n + 1 < len(terms) and behind and end + until >= stop:       # 和下一個病名連在一起的那一段是下一個的
            cuts = [m.end() for m in _CUT.finditer(clause, end, stop)]
            behind = self._run(clause[end:cuts[-1]], kind, table)[0] if cuts else [] if leading else behind
        if not any(side for side, _lid, _detail in (*ahead, *behind)):
            for piece in re.finditer(r"[^,，、;；()（）]+", clause[end:stop]):
                if (alone := self._run(piece[0], kind, ())) and any(side for side, _lid, _detail in alone[0]) and alone[1] >= len(piece[0].rstrip()) and (end + piece.end() < stop or n + 1 == len(terms)):
                    behind = [*behind, *alone[0]]
                    break
        if not any(side for side, _lid, _detail in (*ahead, *behind)) and (labels := [m for m in _LABEL.finditer(clause, 0, start)]):
            ahead = [*ahead, ({"right": RIGHT, "left": LEFT, "both": BOTH}[labels[-1].lastgroup or "both"], 0, "")]
        return _merged(ahead, behind)

    @staticmethod
    def _run(text: str, kind: str, table: Sequence[tuple[re.Pattern[str], str]], back: bool = False) -> tuple[list[Said], int]:
        """從開頭（`back`：到結尾為止）連續讀左右、上下眼瞼、分期。回（(側, 上下, 分期)…, 讀到哪裡）。"""
        tokens, at, found = _TOKENS[kind], 0, []
        while at < len(text):
            m = None
            if gap := _GAP.match(text, at):
                at = gap.end()
            if at >= len(text):
                break
            if new := next(((each.end(), value) for pattern, value in table if (each := pattern.match(text, at))), None):
                if new[1]:
                    found.append((0, 0, new[1]))
                at = new[0]
            elif m := tokens.match(text, at):
                what = m.lastgroup
                if what == "lid":
                    found.append((RIGHT if m[0][0].upper() == "R" else LEFT, 1 if m[0][1].upper() == "U" else 2, ""))
                elif what in ("up", "low"):
                    found.append((0, 1 if what == "up" else 2, ""))
                elif what != "fill":
                    found.append(({"both": BOTH, "right": RIGHT, "left": LEFT}[what or "both"], 0, ""))
                at = m.end()
            elif back:                                      # 只留最後連續的那一段
                word = _ADJECTIVE.match(text, at) or re.compile(r"[A-Za-z]+|.", re.S).match(text, at)
                if word and not _ADJECTIVE.fullmatch(word[0]):
                    found = []
                at = word.end() if word else at + 1
            else:
                break
        return found, at

    # ── 整份病歷 ──
    def ours(self, code: str) -> bool:
        return code in self.codes or code[:3] in ("J32", "J33", "J34", "J35", "J38", "J01", "K00", "K01", "K02", "K03", "K04", "K05", "K06", "K08", "M26", "M27", "K13", "K12") or bool(_EYES_OF_DM.match(code))

    def another(self, code: str, others: Sequence[str]) -> bool:
        """和同一類已經勾的是不同的病，或另一側；只是寫得比較籠統的不算。"""
        def same_disease(one: str, two: str) -> bool:
            return (self._base.get(one, one), self._base.get(two, two)) == (base := self._base.get(one, one), base)

        def clash(one: str, two: str) -> bool:
            if _VAGUE.fullmatch(one) or _VAGUE.fullmatch(two) or one[:3] in ("E10", "E11") and not (_EYES_OF_DM.match(one) and _EYES_OF_DM.match(two) and one[-1] != two[-1]):
                return True
            if not same_disease(one, two):
                return False
            return one in self._variants or two in self._variants or one in (both := {each[2] for each in self._variants.values()}) or two in both
        return code not in others and not any(clash(code, one) for one in others)


def _details(code: str) -> Sequence[tuple[re.Pattern[str], str]]:
    return next((table for codes, table in _DETAILS if codes.fullmatch(code)), ()) if code else ()


def _only(text: str, kind: str, table: Sequence[tuple[re.Pattern[str], str]]) -> bool:
    return Sides._run(text, kind, table)[1] >= len(text)


def _last_cut(clause: str, low: int, high: int) -> int:
    """這個病名前面那一小段從哪裡開始。"""
    marks = [m.end() for m in _CUT.finditer(clause, low, high) if clause[m.end():high].strip()]
    return marks[-1] if marks else low


def _merged(ahead: Sequence[Said], behind: Sequence[Said]) -> list[Said]:
    """「OD moderate stage, OS severe stage」一眼一眼對起來；只寫一種分期的兩眼一樣。"""
    marks = [*ahead, *behind]
    sides = list(dict.fromkeys(side for side, _lid, _detail in marks if side))
    lids = list(dict.fromkeys(lid for _side, lid, _detail in marks if lid))
    details = [detail for _side, _lid, detail in marks if detail]
    if details and details[0][0] == "g" or any(detail[0] == "g" for detail in details):
        return [(0, 0, next(d for d in details if d[0] == "g") + next((d for d in details if d[0] != "g"), ""))]
    if whole := [(side, lid, "") for side, lid, _detail in marks if side and lid]:
        return whole
    if BOTH in sides and len(sides) > 1:
        sides = [BOTH]
    if len(sides) > 1 and len(details) == len(sides):
        return [(side, 0, detail) for side, detail in zip(sides, details, strict=True)]
    detail = details[0] if len(set(details)) == 1 else ""
    return [(side, lid, detail) for side in sides or [0] for lid in lids or [0]] if marks else []


# ── 先蓋住眼、耳的記號，其他規則才不會把「OS」當成別的字 ──
_EYE_MARK = re.compile(r"(?<![\w/.])(?<!\d )O(?:[DSU]|\.[DSU]\.?)(?![\w.]*\w)")
_EAR_MARK = re.compile(r"(?<![\w/])A[DSU](?!\w)")
_LID_MARK = re.compile(r"\b[RL][UL]L\b")
_EAR_TALK = re.compile(r"\b(?:ears?|otitis|ot(?:algia|orrhea|omycosis|osclerosis)|hearing|deafness|tinnitus|cerumen|tympanic|TM|TMP|OME?|A?OE|[AC]OM|CSOM|ASOM|MEE|SNHL|SSNHL|ISSNHL|CHL|MHL|NIHL|HL|BPPV|M[eé]ni[eè]re\S*|cholesteatoma|mastoiditis|myringitis|"
                       r"presb\w+|eustachian|ETD|vestibular|labyrinthitis|perforation|vertigo|MD|VN|hydrops|pinna|aur\w+|othematoma|COE|MOE|NOE|AOE|SOM|COME|SSHL|ISSHL|SHL|drums?|canal|EAC|Tymp\w*|PTA|ABR|audio\w*|grommet|tympano\w+|"
                       r"myringo\w+|mastoid\w*|PET)\b|耳|聽力|\bdB\b", re.I)
_LID_TALK = re.compile(r"\b(?:hordeolum|stye|chalazi\w*|bleph\w*|MGD|meibomi\w*|entropion|ectropion|trichiasis|ptosis|dermatochalasis|(?:eye)?lids?|xanthelasma)\b|眼[瞼皮]|針眼|麥粒腫|霰粒腫|倒睫", re.I)
_DOSE = re.compile(r"(?:\d\s*(?:mg|mcg|g|#|tabs?|caps?|ml|drops?|gtt|%)?|\b(?:PO|po|gtt|drops?|cream|oint\w*))\s*$")


#: 視野檢查的報告、藥典的年版
_NOT_IT = re.compile(r"(?<!\w)(?:VF|HVF)\s*[:：(][^;；。]*|(?<!\w)PDR(?=\s*[:：,]?\s*(?:19|20)\d\d|\s+(?:edition|online|book))")
_AFTER_NAME = re.compile(rf"\s*(?:to|on)\s+(?:the\s+)?(?:{_R}|{_L}|R\b|L\b)(?:\s+side)?|\s*(?:,|with|w/|c\s|\+|and|合併|併)?\s*{_EDEMA}|\s+(?-i:od|os|ou)(?=\s*(?:$|[,，;；.。(（+/]))|\s*(?:{_R}|{_L}|both eyes|both ears|[雙兩][眼耳])(?:\s*(?:eye|ear|side)s?|[眼耳側])?(?=\s*(?:$|[,，;；.。(（+/]))", re.I)
_MARKED = (re.compile(r"[\s,:(]*(O\.?[DSU]\b|A[DSU]\b|[雙兩左右]眼|[雙兩左右]耳|(?:left|right|both) (?:eye|ear)s?\b)", re.I), re.compile(r"(?<![A-Za-z])(O\.?[DSU]\.?|A[DSU]|[雙兩左右]眼|[雙兩左右]耳|(?:left|right|both) (?:eye|ear)s?)[\s,:]*$", re.I))


def until_side(clause: str, end: int) -> int:
    """縮寫後面接著寫的左右、黃斑部水腫到哪裡為止（「DNS to left」「CRVO with ME」）。"""
    while m := _AFTER_NAME.match(clause, end):
        end = m.end()
    return end


def which(whole: str, start: int, end: int, codes: Sequence[str]) -> str:
    """縮寫有好幾種意思、旁邊寫了哪一眼或哪一耳：只有一個是眼睛（耳朵）的病時就是它（「PSC OD」是白內障）。"""
    mark = _MARKED[0].match(whole, end) or _MARKED[1].search(whole[:start])
    if not mark:
        return ""
    eye = mark[1][0] in "Oo" or mark[1].endswith("眼") or "eye" in mark[1].lower()
    fit = [code for code in codes if code[0] == "H" and (code[1] < "6") is eye or eye and code == "Z96.1"]
    return fit[0] if len(fit) == 1 else ""


_FAMILY_OF = re.compile(r"\s*(?:in\s+)?(?:family (?:history|hx)|F/?Hx?\b|家族史)", re.I)
_GONE = re.compile(r"[\s#\d]*(?:extracted|removed)\s*(?:in\s*)?(?:19|20)\d\d|[^,，;；。]{0,16}[,，]\s*(?:none|not any\s?more|no longer)(?: now)?\s*$", re.I)
_OPERATED = re.compile(r"(?:\s*(?:hx|history))?\s*,?\s*(?:s/p|status post|post|after|術後|已)\s*(?:-?\s*op\b|phaco\w*|ECCE|ICCE|excision|surgery|operation|extraction|removal|FESS|ESS\b|SMP|septo\w+|turbino\w+|tonsil+ectomy|T&A|adeno\w+|LMS|odontectomy|PPV|TPPV|SB\b|SBP|vitrectomy|tympano\w+|mastoid\w+|開刀|手術|切除|拔除)(?!.*(?:today|this visit|今[天日]|recur|residual|復發|殘留))", re.I)
_REMOVED = re.compile(r"H(?:11\.0|2[56]|33|35\.3[47]|43|7[12]|66\.[123])|J03|J3(?:3|4\.[123]|5|8\.[12])|K01|K04\.8|K09|D11")
_AFTER_OP = re.compile(r"\b(?:post|after|following)[- ]\s*$", re.I)
_LASER_FOR = re.compile(r"\b(?:LASIK|LASEK|SMILE|PRK|ICL)\b[^;；。]{0,24}\bfor\s+$", re.I)


_JOINED = re.compile(r"\s*(?:with|w/|c/|c\s|and|&|\+|合併|併)\s*", re.I)
_OPENS = re.compile(r"(?:^|[(（,，;；:：+/&]|\b(?:and|with)\b)\s*$", re.I)


def beside(whole: str, clause: str, start: int, end: int, others: Iterable[int]) -> int:
    """縮寫是單獨一項診斷的寫法：「(NS OU, PSC OD)」「CRS with nasal polyps」。回這一項到哪裡為止，不是就回 0。`others`：別的病名從哪裡開始。"""
    if _OPENS.search(clause[:start]) and _MARKED[0].match(whole, end):
        return end
    return len(clause) if (m := _JOINED.match(clause, end)) and m.end() in others else 0


#: 說得清楚的寫了，同一個病比較籠統的那個就不用（「Cataract OU (NS OU)」）
_ROUGH = (("H26.9", re.compile(r"H25|H26\.[0-3]|Q12")), ("J31.0", re.compile(r"J30")), ("C44.92", re.compile(r"C(?:0[0-6]|1[0-3]|32)")), ("H52.7", re.compile(r"H52\.[0-4]")))


def rough(codes: Iterable[str]) -> set[str]:
    every = set(codes)
    return {vague for vague, clear in _ROUGH if vague in every and any(clear.match(code) for code in every)}


def turned_down(clause: str, start: int, end: int, code: str) -> str:
    """「glaucoma family history」不是這個病人的（"skip"）；「pterygium s/p excision」「LASIK for myopia」是以前的（"ask"）。"""
    if _FAMILY_OF.match(clause, end) or _REMOVED.match(code) and _AFTER_OP.search(clause[:start]) and re.match(r"\s*(?:surgery|op\b|operation|extraction)", clause[end:], re.I):
        return "skip"
    return "ask" if code[:1] in tuple("HJKM") and _GONE.match(clause, end) or _REMOVED.match(code) and _OPERATED.match(clause, end) or code[:3] == "H52" and _LASER_FOR.search(clause[:start]) else ""


def hide(clause: str, ear: bool) -> str:
    """OD、OS、OU（同一句說的是耳朵的病時 AD、AS、AU；眼瞼的病時 RUL…）換成一樣長的空白或逗號。"""
    def blank(m: re.Match[str]) -> str:
        if _DOSE.search(clause[max(m.start() - 12, 0):m.start()]):
            return m[0]
        between = clause[:m.start()].rstrip()[-1:].isalnum() and clause[m.end():].lstrip()[:1].isalnum()
        return ("," if between else " ") + " " * (len(m[0]) - 1)
    if "O" in clause:
        clause = _EYE_MARK.sub(blank, clause)
    if "V" in clause or "P" in clause:
        clause = _NOT_IT.sub(lambda m: " " * len(m[0]), clause)
    if ear and "A" in clause and _EAR_TALK.search(clause):
        clause = _EAR_MARK.sub(blank, clause)
    return _LID_MARK.sub(blank, clause) if "L" in clause and _LID_TALK.search(clause) else clause


# ── 一整串才是一個代碼的 ──
class Whole(NamedTuple):
    start: int
    end: int
    codes: tuple[str, ...]
    sure: bool = True


_WORDS_DR = r"diabetic retinopathy|糖尿病(?:性)?視網膜病變"
_DR = re.compile(rf"(?P<calm>stable\s+)?(?:(?P<sev>(?:very )?(?:mild|moderate|severe)|[輕中重]度|嚴重)(?:\s*(?:-|to)\s*(?P<sev2>moderate|severe))?\s*)?"
                 rf"(?:(?P<non>(?-i:NPDR)\b|non[- ]?proliferative\s+(?:(?-i:DR)\b|{_WORDS_DR})|非增[殖生][性型](?:{_WORDS_DR}))|(?P<pro>(?-i:PDR)\b|proliferative\s+(?:(?-i:DR)\b|{_WORDS_DR})|增[殖生][性型](?:{_WORDS_DR}))"
                 rf"|(?P<bare>(?-i:BDR|DR)\b|{_WORDS_DR}))", re.I)
_BEFORE_DR = re.compile(r"(?:(?:type\s*(?:1|2|I{1,2})|(?-i:T[12]))\s*(?:DM|diabetes(?: mellitus)?)|(?:DM|diabetes(?: mellitus)?)(?:\s*,?\s*type\s*(?:1|2|I{1,2}))?|(?-i:IDDM|NIDDM)|(?:第[一二]型)?糖尿病)\s*(?:,|with|w/|c/?|and|\+|/|合併|併|complicated (?:with|by))?\s*$", re.I)
_TYPE_1 = re.compile(r"\b(?:type\s*(?:1|I)\b|T1\s*DM|IDDM)|第一型", re.I)
_AFTER_DR = ((re.compile(rf"(?:no|without|w/o|無|沒有)\s*(?:{_EDEMA})", re.I), "calm"), (re.compile(_EDEMA, re.I), "wet"), (re.compile(r"very mild|mild\b|輕度", re.I), "2"), (re.compile(r"moderate\b|中度", re.I), "3"),
             (re.compile(r"severe\b|重度|嚴重", re.I), "4"), (re.compile(r"(?:combined )?(?:TRD|traction(?:al)? retinal detachment)(?:\s*(?:and|/|\+)\s*(?:RRD|rhegmatogenous retinal detachment))?(?:\s*,?\s+(?:(?:not )?(?:involving|sparing)(?: the)? macula|macula (?:not involved|spared|on|involved|off)\b))?", re.I), "trd"))
_HAS_SIDE = re.compile(r"\bO[DSU]\b", re.I)
_CAUSE = re.compile(r"\b(?:d/t|due to|secondary to|2nd to|from)\s*$", re.I)
_SINUS = r"(?:maxillary|ethmoid(?:al)?|frontal|sphenoid(?:al)?)"
_SINUSES = re.compile(rf"(?P<when>(?:(?:acute|chronic|recurrent|bilateral|left|right)\s+)*){_SINUS}(?:\s*(?:,|/|\+|&|and|, and)\s*{_SINUS})+\s+(?:rhino)?sinusitis", re.I)
_BITE = re.compile(r"(?:Angle'?s?\s+)?cl(?:ass|\.)?\s+(?P<a>I{1,3}|[1-3])\s*(?:[,，]?\s*div(?:ision)?\.?\s*(?:II?|[12])\s*)?malocclusion|malocclusion\s*[,(]?\s*(?:Angle'?s?\s+)?class\s+(?P<b>I{1,3}|[1-3])\b|Angle'?s?\s+(?:class|classification)\s+(?P<c>I{1,3}|[1-3])\b", re.I)
_SURFACE = {"5": r"occlusal|pit (?:and|&) fissure|chewing surface|咬合面", "6": r"smooth[- ]surface|(?:inter)?proximal|mesial|distal|buccal|cervical|鄰接面|平滑面"}
_DEPTH = {"1": r"(?:limited to |into |in )?(?:the )?enamel|琺瑯質", "2": r"(?:into |penetrating (?:into )?|reaching |to )?(?:the )?dentine?|象牙質|牙本質", "3": r"(?:into |to |penetrating (?:into |to )?|reaching |with )(?:the )?pulp(?: (?:exposure|involvement))?|及牙?髓|達牙?髓"}
_CARIES = re.compile(rf"(?P<s5>{_SURFACE['5']})?(?P<s6>{_SURFACE['6']})?\s*(?:surface\s+)?(?:deep\s+)?(?:dental\s+)?(?:caries|齲齒|蛀牙)\s*[,(]?\s*(?:(?P<d1>{_DEPTH['1']})|(?P<d2>{_DEPTH['2']})|(?P<d3>{_DEPTH['3']}))", re.I)
_QUICK = re.compile(r"retinopathy|DR\b|視網膜病變|sinusitis|class|malocclusion|caries|齲齒|蛀牙|SCC|cancer|carcinoma|\bca\b|癌|parotid|submandibular|sj[oö]gren|fish ?bone|foreign|\bFB\b|recession|K[ -]?FB|denture|impact|X\(T\)", re.I)
#: 口腔、咽喉的癌症寫在哪裡（前面的先比）；嘴唇不在這裡：可能是皮膚
_SITES = (("C01", r"(?:tongue base|base of (?:the )?tongue|BOT\b)"), ("C02.1", r"(?:lateral (?:border of (?:the )?)?tongue|tongue[\s,]*(?:SIDE\s*)?(?:lateral )?(?:border|margin|edge)|tip of (?:the )?tongue|tongue tip)"), ("C02.2", r"(?:ventral (?:surface of (?:the )?)?tongue|tongue,? ventral)"),
          ("C02.0", r"(?:dorsal (?:surface of (?:the )?)?tongue|dorsum of (?:the )?tongue|tongue dorsum)"), ("C06.2", r"(?:retromolar(?: (?:trigone|area|region|pad))?|RMT\b)"), ("C06.0", r"(?:buccal(?: mucosa)?|cheek mucosa)"), ("C03.1", r"(?:lower (?:gingiva\w*|gums?|alveolar ridge)|mandibular gingiva)"),
          ("C03.0", r"(?:upper (?:gingiva\w*|gums?|alveolar ridge)|maxillary gingiva)"), ("C03.9", r"(?:gingiva\w*|gums?\b)"), ("C04.9", r"(?:mouth floor|floor of (?:the )?mouth|FOM\b)"), ("C05.0", r"hard palate"), ("C05.1", r"soft palate"), ("C09.9", r"tonsil(?:lar)?(?! cyst)"),
          ("C12", r"p[iy]riform sinus"), ("C13.9", r"hypopharyn\w+"), ("C10.9", r"oropharyn\w+"), ("C32.0", r"glottis|glottic|vocal (?:cord|fold)"), ("C32.1", r"supraglott\w+"), ("C02.9", r"tongue"))
_SIDE_OF = r"(?:(?:left|right|lt\.?|rt\.?|l't\.?|r't\.?|bil\.?|bilateral)\s+)?"
_CANCER = r"(?:SCC|squamous cell ca(?:rcinoma)?|verrucous (?:ca|carcinoma)|cancer|carcinoma|(?-i:[Cc]a|CA)(?![\w\d-]))"
_CANCERS = tuple((code, re.compile(rf"\b{_CANCER}\s*(?:,|-|:|\(|of|at|over|in|on)?\s*(?:the\s+)?{_SIDE_OF}(?:{site.replace('SIDE', _SIDE_OF)})(?![\w-])|\b{_SIDE_OF}(?:{site.replace('SIDE', _SIDE_OF)})\s+{_CANCER}(?!\w)(?P<edge>[\s,(]*{_SIDE_OF}lateral (?:border|margin))?", re.I)) for code, site in _SITES)
_NOT_FROM = re.compile(r"(?:met\w*(?: from| to)?|in situ|dysplasia)\s*$", re.I)
_GLAND = re.compile(rf"(?:warthin'?s?(?: tumou?r)?|pleomorphic adenoma|benign mixed tumou?r|benign tumou?r)\s*(?:,|of|at|in|over|\()?\s*(?:the\s+)?{_SIDE_OF}(?:(?P<p>parotid)|(?P<s>submandibular))(?: gland| tail)?|{_SIDE_OF}(?:(?P<p2>parotid)|(?P<s2>submandibular))(?: gland)?\s*(?:warthin'?s?(?: tumou?r)?|pleomorphic adenoma|benign mixed tumou?r)", re.I)
_SICCA = re.compile(r"(?:primary |secondary )?sj[oö]gren'?s?(?: syndrome| disease)?\s*(?:with|,|\+|w/)\s*(?:(?-i:KCS)\b|keratoconjunctivitis(?: sicca)?)", re.I)
_FISH = re.compile(r"\bfish ?bones?\b[^.;；。]{0,24}?\b(?:(?P<t>throat|pharynx|oropharynx|hypopharynx|tonsil|tongue base)|(?P<l>larynx)|(?P<e>o?esophagus))\b|\b(?:throat|pharyngeal|tonsil)[\w ]{0,12}fish ?bone\b", re.I)
_FOREIGN = {"cornea": "T15.00XA", "conj": "T15.10XA", "ear": "T16.9XXA", "nose": "T17.1XXA"}
_BODY = re.compile(rf"\b(?P<what>foreign body|FB)\s*(?:,|\(|in|of|at|over)?\s*(?:the\s+)?{_SIDE_OF}(?:(?P<cornea>cornea)|(?P<conj>conjunctiva)|(?P<ear>ear(?: canal)?|EAC|external (?:auditory|ear) canal)|(?P<nose>nose|nostril|nasal cavity))\b", re.I)
_RECESSION = re.compile(r"(locali[sz]ed|generali[sz]ed)\s+(?:gingival|gum) recession|(?:gingival|gum) recession\s*[,(]\s*(locali[sz]ed|generali[sz]ed)", re.I)
_K_FB = re.compile(r"(?<!\w)K[ -]?FB\b")
_DENTURE = re.compile(r"(?:traumatic\s+)?ulcers?\b[^.;；。]{0,14}\bdentures?(?:[- ](?:related|induced))?|\bdentures?[ -](?:(?:related|induced|sore)\s+)?(?:traumatic\s+)?ulcers?", re.I)
_IMPACTED = re.compile(r"\bimpact(?:ed|ion)\s*(?:of\s*)?#?\s*[1-4][1-8]\b|(?<![\d./])#?[1-4]8\s*(?:(?:horizontal|vertical|mesio?angular|disto?angular|mesial|full|bony)\s*)*impact(?:ed|ion)\b", re.I)
_X_T = re.compile(r"(?<!\w)X\(T\)'?(?!\w)")


def wholes(clause: str, eye: bool) -> list[Whole]:
    """糖尿病視網膜病變、好幾個鼻竇的鼻竇炎、第幾級咬合不正、哪一面蛀到哪一層。`eye`：有勾眼科，縮寫才算。"""
    if not _QUICK.search(clause):
        return []
    found = _retinas(clause, eye)
    found += [Whole(m.start(), m.end(), ("M35.01",)) for m in _SICCA.finditer(clause)] + [Whole(m.start(), m.end(), ("H50.34",)) for m in (_X_T.finditer(clause) if eye else ())]
    found += [Whole(m.start(), m.end(), (code,)) for pattern, code in ((_K_FB, "T15.00XA"), (_DENTURE, "K12.1"), (_IMPACTED, "K01.1")) for m in pattern.finditer(clause)]
    found += [Whole(m.start(), m.end(), ("D11.0" if m["p"] or m["p2"] else "D11.7",)) for m in _GLAND.finditer(clause)]
    found += [Whole(m.start(), m.end(), ("T17.328A" if m["l"] else "T18.128A" if m["e"] else "T17.228A",)) for m in _FISH.finditer(clause)]
    found += [Whole(m.start(), m.end("what"), (_FOREIGN[m.lastgroup or ""],)) for m in _BODY.finditer(clause)] + [Whole(m.start(), m.end(), ("K06.010" if (m[1] or m[2]).lower().startswith("l") else "K06.020",)) for m in _RECESSION.finditer(clause)]
    for code, pattern in _CANCERS if re.search(_CANCER, clause, re.I) and not tumours.is_over(clause) else ():        # 沒有復發的，照 `tumours`：現有癌症和癌症病史都列出
        for m in pattern.finditer(clause):
            if not any(one.start < m.end() and m.start() < one.end for one in found) and not _NOT_FROM.search(clause[:m.start()]):
                found.append(Whole(m.start(), m.end(), ("C02.1" if m["edge"] and code == "C02.9" else code,)))
    for m in _SINUSES.finditer(clause):
        when = m["when"].lower()
        found.append(Whole(m.start(), m.end(), ("J01.81" if "recurrent" in when else "J01.80",) if "acute" in when else ("J32.8",)))
    for m in _BITE.finditer(clause):
        which = (m["a"] or m["b"] or m["c"]).upper()
        found.append(Whole(m.start(), m.end(), (f"M26.21{which if which.isdigit() else len(which)}",)))
    for m in _CARIES.finditer(clause):
        depth = next(n for n in "123" if m[f"d{n}"])
        if surface := next((n for n in "56" if m[f"s{n}"]), ""):
            found.append(Whole(m.start(), m.end(), (f"K02.{surface}{depth}",)))
    return found


def _retinas(clause: str, eye: bool) -> list[Whole]:
    found: list[Whole] = []
    marks = list(_DR.finditer(clause))
    for n, m in enumerate(marks):
        stop = marks[n + 1].start() if n + 1 < len(marks) else len(clause)
        before = _BEFORE_DR.search(clause[:m.start()])
        kind = "1" if _TYPE_1.search(clause) else "2"
        grade = {"m": "2", "輕": "2", "中": "3", "s": "4", "重": "4", "嚴": "4", "v": "2"}.get((m["sev"] or " ")[0].lower(), "")
        grade = "3" if (m["sev"] or "").lower().endswith("moderate") else "4" if (m["sev"] or "").lower().endswith("severe") else grade
        grade = {"moderate": "3", "severe": "4"}.get((m["sev2"] or "").lower(), grade)
        wet: dict[int, bool] = {}                           # 哪一眼有黃斑部水腫；0 是沒說哪一眼
        sides: list[int] = []
        trd, last, at = "", "", m.end()
        while at < stop:                                    # 後面接著寫的：哪一眼、多嚴重、有沒有黃斑部水腫
            gap = _GAP.match(clause, at)
            here = gap.end() if gap else at
            if hit := next(((each, what) for pattern, what in _AFTER_DR if (each := pattern.match(clause, here, stop))), None):
                each, last = hit
                if last in ("wet", "calm"):
                    wet[0] = last == "wet"
                elif last == "trd":
                    trd = each[0]
                else:
                    grade = last
            elif (each := _TOKENS[EYE].match(clause, here, stop)) and each.lastgroup in ("both", "right", "left", "fill"):
                if each.lastgroup != "fill":
                    side = {"both": BOTH, "right": RIGHT, "left": LEFT}[each.lastgroup]
                    if last == "wet" and sides:
                        wet[side] = wet.pop(0, True)        # 「NPDR OU, with DME OD」
                    else:
                        sides.append(side)
            else:
                break
            at = each.end()
        if not sides:
            sides = [side for side, _lid, _detail in Sides._run(clause[_last_cut(clause, 0, m.start()):m.start()], EYE, (), True)[0] if side]
            sides = sides or [{"right": RIGHT, "left": LEFT, "both": BOTH}[each.lastgroup or "both"] for each in list(_LABEL.finditer(clause, 0, m.start()))[-1:]]
        if not sides and len(marks) == 1 and _CAUSE.search(clause[:m.start()]) and len(only := {each[0].upper() for each in _HAS_SIDE.finditer(clause)}) == 1:       # 「NVG OD d/t PDR」
            sides = [{"OD": RIGHT, "OS": LEFT, "OU": BOTH}[only.pop()]]
        short = m[0].rstrip().endswith(("DR", "BDR"))
        alone = not clause[m.end():].strip(" .,，") and re.fullmatch(r"\s*(?:\d{1,2}[.)]|A:|imp\w*:)?\s*", clause[:m.start()], re.I) and not m["bare"]
        if short and not before and not (eye and (sides or wet or alone)):
            continue
        eyes = {one for side in sides for one in ((RIGHT, LEFT) if side == BOTH else (side,))}
        swollen = {one for side, yes in wet.items() if yes for one in ((RIGHT, LEFT) if side in (0, BOTH) else (side,))}
        head = f"E1{0 if kind == '1' else 1}.3"
        edges = (before.start() if before else m.start(), at)
        if trd and m["pro"] and re.fullmatch("TRD|traction(?:al)? retinal detachment", trd, re.I):                 # 沒說有沒有拉到黃斑部
            found.append(Whole(*edges, tuple(f"{head}5{n}{_eye_digit(eyes)}" for n in "23"), False))
            continue
        level = "5" if m["pro"] else (grade or "2") if m["non"] else "1"
        if m["bare"]:
            found.append(Whole(*edges, (f"{head}1{1 if swollen and wet else 9}",)))
            continue
        dry = "9"
        if trd:
            dry = "4" if re.search("RRD|rhegma", trd) else "3" if re.search("not |spar|macula on", trd, re.I) else "2"
        elif m["calm"] and m["pro"]:
            dry = "5"
        codes = [f"{head}{level}{dry}{_eye_digit(eyes)}"]
        if swollen:
            codes = [f"{head}{level}{'1' if each else dry}{_eye_digit(group)}" for each in (True, False) if (group := (eyes & swollen if each else eyes - swollen))] if eyes else [f"{head}{level}19"]
        found.append(Whole(*edges, tuple(codes)))
    return found


def _eye_digit(eyes: set[int]) -> str:
    return "9" if not eyes else "3" if len(eyes) == 2 else str(next(iter(eyes)))


def every_code(book: Book) -> list[str]:
    """`wholes` 可能給的代碼。"""
    return [code for code in book.codes if re.match(r"E1[01]\.3[1-5]|J01\.8|J32\.8|M26\.21|K02\.[56]|M35\.01|K01\.1|K12\.1|H50\.34|D11\.[07]|K06\.0[12]0|T1[56]\.|T17\.(?:1XXA|[23]28A)|T18\.128A|C(?:0[1-69]|10|12|13|32)", code)]


#: 兩耳的聽力損失不同種：「一側…對側聽力受限」的代碼
_HEARING = {"H90.1": "H90.A1", "H90.4": "H90.A2", "H90.7": "H90.A3"}


def hearing(codes: Iterable[str]) -> dict[str, str]:
    """右耳混合性、左耳感音性：各自改用「對側聽力受限」的代碼。"""
    ears = {code[-1]: code for code in codes if code[:5] in _HEARING and len(code) == 6}
    if len(ears) < 2 or ears["1"][:5] == ears["2"][:5]:
        return {}
    return {code: _HEARING[code[:5]] + code[-1] for code in ears.values()}
