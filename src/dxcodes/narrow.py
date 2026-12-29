"""把「未明示」的代碼換成病歷寫的那一個：左右、部位、第幾期、第幾度。

不列表：官方名稱去掉左右、部位、分期之後一樣的，就是同一個病的不同細節（腕隧道症候群「未明示上肢」和「右側上肢」）。
換成的代碼多出來的字，病歷都要有寫；分不出高下就不換。
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from typing import NamedTuple

from . import words
from .book import Book, visit
from .quick import change, rule

#: 左右、部位、分期：只有這些字可以多出來
_SIDES = frozenset(("right", "left", "bilateral"))
_PLACES = frozenset("knee hip shoulder elbow wrist hand ankle foot heel toe finger thumb index middle ring little sacral buttock back leg arm calf thigh "
                    "midfoot forearm eye ear eyelid upper lower head neck axilla groin breast cervical thoracic lumbar lumbosacral femur tibia fibula radius ulna "
                    "humerus clavicle patella quadrant outer inner central nipple areola lobe bronchus kidney ovary testis descended undescended".split())
_GRADES = frozenset((*(f"stage{n}" for n in range(5)), *(f"degree{n}" for n in range(1, 4)), "mild", "moderate", "severe", "unstageable"))
_DETAILS = _SIDES | _PLACES | _GRADES
_FILLER = frozenset("of the a in on at and or site part region side joint area skin over stage severity degree".split())

_NUMBER = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "first": "1", "second": "2", "third": "3", "fourth": "4", "1st": "1", "2nd": "2", "3rd": "3", "4th": "4",
           "一": "1", "二": "2", "三": "3", "四": "4"}
_SAME = tuple((rule(pattern), new) for pattern, new in (
    (r"\blower (?:extremit(?:y|ies)|limbs?|legs?)\b", "leg"), (r"\bupper (?:extremit(?:y|ies)|limbs?)\b", "arm"), (r"\bboth\b|\bbil\b\.?|\bbilat\b\.?", "bilateral"),
    (r"\b(?:index|middle|ring|little) finger\b", lambda m: m[0].split()[0]), (r"\bcoccy(?:x|geal)\b|\bsacr(?:um|al) region\b|\bsacrum\b", "sacral"), (r"\bischi(?:um|al(?: tuberosity)?)\b", "buttock"),
    (r"\b(?:stage|grade|st\.?)\s*(iv|i{1,3}|[0-4])\b", lambda m: f"stage{_NUMBER.get(m[1], m[1])}"),
    (r"\b(1st|2nd|3rd|first|second|third)[- ]degree\b", lambda m: f"degree{_NUMBER[m[1]]}"),
    (r"\bfemoral\b", "femur"), (r"\btibial\b", "tibia"), (r"\bc[- ]?spine\b", "cervical"), (r"\bl[- ]?spine\b", "lumbar"), (r"\bt[- ]?spine\b", "thoracic"),
))
_SHORT_SIDES = ((rule(r"\b(?:rt|r't|r)\b(?!\s*/)\.?"), "right"), (rule(r"\b(?:lt|l't|l)\b(?!\s*/|-?spine)\.?"), "left"))
_EYES = {"OD": "right", "OS": "left", "OU": "bilateral"}
_CHINESE = tuple((rule(pattern), f" {new} ") for pattern, new in (
    ("雙側|兩側|雙(?=[眼耳手足腳腿膝肩髖踝肘腕])", "bilateral"), ("右側?", "right"), ("左側?", "left"), ("足跟|腳跟", "heel"), ("尾骨|薦骨|薦椎", "sacral"),
    ("膝蓋?", "knee"), ("肩", "shoulder"), ("髖", "hip"), ("踝", "ankle"), ("肘", "elbow"), ("腕", "wrist"), ("拇指", "thumb"), ("食指", "index"), ("中指", "middle"),
    ("無名指", "ring"), ("小指", "little"), ("上眼[皮瞼]", "upper eyelid"), ("下眼[皮瞼]", "lower eyelid"), ("眼", "eye"), ("耳", "ear"), ("臀", "buttock"), ("手", "hand"), ("坐骨", "buttock"), ("[足腳]", "foot"),
    ("頸椎", "cervical"), ("胸椎", "thoracic"), ("腰椎", "lumbar"), ("乳", "breast"), ("腿", "leg"),
))
_CHINESE_GRADE = rule(r"第?\s*([1-4一二三四])\s*([期級度])")

#: 官方名稱寫法不同、上面的規則找不到的
_OTHERS = {
    "M19.90": {"knee": "M17.9", "hip": "M16.9", "shoulder": "M19.019", "elbow": "M19.029", "wrist": "M19.039", "hand": "M19.049", "ankle": "M19.079", "foot": "M19.079"},
    "M17.9": {"right": "M17.11", "left": "M17.12", "bilateral": "M17.0"}, "M16.9": {"right": "M16.11", "left": "M16.12", "bilateral": "M16.0"},
    "M17.10": {"right": "M17.11", "left": "M17.12", "bilateral": "M17.0"}, "M17.30": {"right": "M17.31", "left": "M17.32", "bilateral": "M17.2"}, "M16.10": {"right": "M16.11", "left": "M16.12", "bilateral": "M16.0"}, "M16.50": {"right": "M16.51", "left": "M16.52", "bilateral": "M16.4"},
    "M18.9": {"right": "M18.11", "left": "M18.12", "bilateral": "M18.0"}, "M06.9": {}, "M54.9": {"cervical": "M54.2", "neck": "M54.2", "thoracic": "M54.6", "lumbar": "M54.50"},
}


def _normal(text: str) -> str:
    text = text.lower()
    return change(_SAME, text)


def _parts(name: str) -> tuple[frozenset[str], frozenset[str]]:
    """官方名稱 →（病名的字, 細節的字）。"""
    parts = {words.root(part) for part in re.findall(r"[a-z0-9]+", _normal(name))} - _FILLER - {"unspecified"}
    return frozenset(parts - _DETAILS), frozenset(parts & _DETAILS)


def mentioned(text: str, eyes: bool = False) -> frozenset[str]:
    """病歷這一小段提到的細節。`eyes`：眼科的病才把 OD、OS 當成左右眼。"""
    if eyes:
        text = re.sub(r"\bO[DSU]\b", lambda m: f" {_EYES[m[0]]} eye ", text)
    text = _CHINESE_GRADE.sub(lambda m: f" {'degree' if m[2] == '度' else 'stage'}{_NUMBER.get(m[1], m[1])} ", text)
    text = change(_CHINESE, text)
    text = text.lower()
    for short, side in _SHORT_SIDES:
        text = short.sub(side, text)
    found = {words.root(part) for part in re.findall(r"[a-z0-9]+", _normal(text))} & _DETAILS
    if {"right", "left"} <= found:
        found = found - {"right", "left"} | {"bilateral"}
    return frozenset(found)


def only_details(text: str) -> bool:
    """這一小段只寫了左右、部位、分期（「…, right, stage 3」），是接著前面那個病說的。"""
    left = change(_CHINESE, _CHINESE_GRADE.sub("", text), "")
    left = left.lower()
    for short, side in _SHORT_SIDES:
        left = short.sub(side, left)
    parts = {words.root(part) for part in re.findall(r"[a-z0-9]+|[一-鿿]", _normal(left))}
    return bool(text.strip()) and parts <= _DETAILS | _FILLER | {"側", "部", "of"}


class _Name(NamedTuple):
    code: str
    chinese: str
    disease: frozenset[str]
    details: frozenset[str]
    vague: int


class Narrower:
    """只留下可能用到的那幾類代碼的名稱；第一次用到時才整理。"""

    def __init__(self, book: Book, codes: Iterable[str]) -> None:
        self._rows: dict[str, tuple[str, str, str]] = {}              # 一類一段字（代碼、英文、中文），用到才切開：省一半記憶體
        wanted = {code[:3] for code in codes if "nspecified" in book.english[book.row[code]] or code in _OTHERS}
        for family in wanted | {code[:3] for table in _OTHERS.values() for code in table.values()}:
            rows = list(book.under(family))
            self._rows[family] = "\n".join(book.codes[n] for n in rows), "\n".join(book.english[n] for n in rows), "\n".join(book.chinese[n] for n in rows)
        self._ready: dict[str, dict[str, _Name]] = {}

    def _family(self, code: str) -> dict[str, _Name]:
        family = code[:3]
        if family not in self._ready:
            self._ready[family] = {c: _Name(c, chinese, *_parts(english), Counter(re.findall(r"[a-z]+", english.lower()))["unspecified"])
                                   for c, english, chinese in zip(*(text.split("\n") for text in self._rows.get(family, ())), strict=True)}
        return self._ready[family]

    def place(self, code: str) -> str:
        """沒寫左右的代碼說的是哪一個關節；已經寫了左右、不只一處的是空的。"""
        one = self._family(code).get(code)
        details = one.details if one and one.vague else frozenset()
        return next(iter(details)) if len(details) == 1 and not details & _SIDES else ""

    def __call__(self, code: str, text: str) -> tuple[str, str]:
        """（代碼, 中文名稱）；沒有更明確的就是 ("", "")。"""
        said = mentioned(text, eyes=code[0] == "H")
        best = ("", "")
        for _ in range(3):                      # 退化性關節炎 → 膝 → 右膝
            step = next((new for word, new in _OTHERS.get(code, {}).items() if word in said), "") or self._closest(code, said)
            if not step:
                return best
            best, code = (step, self._family(step)[step].chinese), step
        return best

    def _closest(self, code: str, said: frozenset[str]) -> str:
        names = self._family(code)
        base = names.get(code)
        if base is None or not base.vague or not said:
            return ""
        fits = []
        for one in names.values():
            more = one.details - base.details
            if (one.disease == base.disease and more and more <= said and visit(one.code) == visit(code) and one.vague < base.vague
                    and base.details - one.details <= {"eye", "ear"}):
                fits.append((-len(more), one.vague, len(one.details), one.code))
        fits.sort()
        if not fits or len(fits) > 1 and fits[0][:3] == fits[1][:3]:
            return ""
        return fits[0][3]
