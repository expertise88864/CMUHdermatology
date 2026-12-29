"""病名找到以後，照整句話、整份病歷寫的把代碼補完整：第幾節、哪一側、兩側各一個、中風後遺症。

`notes.Reader` 用；放在這裡是因為只有骨科、神經、復健、急診的病需要。
"""
from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from datetime import date
from typing import Any

from . import bones, emergency, fractures, injuries, narrow
from .book import Book
from .phrases import DENIED, DOUBTFUL

_STROKE_LEFT = re.compile(r"I6[0-39]|Z86\.73|G81|R13|R47")
_ACHES = re.compile(r"M54\.[2569]|M25\.5|M79\.[16]|M21\.(?:9|37)|M62\.81|M79\.8|R5[13]")
_POISON = re.compile(r"T(?:3[6-9]|4\d|50|5[1-9]|6[0-5])")
_SITED = re.compile(r"G|M(?!54\.[2569])|S|T")


class Closer:
    """`names`：代碼 → 正式中文名稱，和 `Reader` 共用同一份。"""

    def __init__(self, book: Book, narrower: narrow.Narrower, names: dict[str, str]) -> None:
        self._spine, self._narrow, self._names = bones.Spine(book), narrower, names
        english = {code: book.english[n] for letter in "GMST" for n in book.under(letter) if len(code := book.codes[n]) > 6}
        self._both = {code: whole for code in english if code[-1] == "1" and "bilateral" in english.get(whole := f"{code[:-1]}3", "").lower() and "right" in english[code].lower()}       # 官方有「雙側」的，名稱不一定寫部位
        official = dict(zip(book.codes, book.chinese, strict=True))
        self._whole_names = {whole: official[whole] for whole in self._both.values()}
        self.hurts = fractures.every_code() | emergency.every_code() | {injuries.again(code) for code in injuries.every_code()}
        self.codes = (*self.hurts, *bones.CODES, *self._spine.codes, *emergency.SYMPTOM_CODES)

    def mirrored(self, one: str, other: str) -> bool:
        """名稱只差左右的兩個代碼。"""
        a, b = self._names.get(one, ""), self._names.get(other, "")
        return a != b and one[:5] == other[:5] and "右" in a + b and a.replace("右", "左") == b.replace("右", "左")

    def each_side(self, code: str, around: str) -> list[str]:
        """寫了兩側、官方沒有「雙側」的代碼：右、左兩個。皮膚科的病不這樣拆。"""
        told = narrow.mentioned(around)
        if code[0] in "CDL" or "bilateral" not in told:
            return []
        both = [self._narrow(code, " ".join((*(told - {"bilateral"}), side))) for side in ("right", "left")]
        if not all(one for one, _name in both):
            return []
        self._names |= dict(both)
        if whole := self._both.get(both[0][0]):
            self._names.setdefault(whole, self._whole_names[whole])
            return [whole]
        return [one for one, _name in both] if self.mirrored(both[0][0], both[1][0]) else []

    def in_the_clause(self, code: str, clause: str, start: int, end: int, terms: Sequence[tuple[int, int, Any]], lefty: bool) -> str:
        """第幾節、全層或部分、偏癱是不是慣用側：這個病和前後兩個病之間寫了就用寫的那一個。"""
        low, high = max((b for _a, b, _entry in terms if b <= start), default=0), min((a for a, _b, _entry in terms if a >= end), default=len(clause))
        near = clause[low:high] if code[:3] != "G82" else clause
        known, code = code, self._spine.at(bones.finer(code, near), near if bones.region(near)[0] else clause)
        if code not in self._names:                                 # 拼出來的代碼沒有這一個：用原來的
            code = known
        if code[:3] in ("M24", "M25") and (side := bones.only_side(clause)):              # 「L't distal radius fracture, wrist stiffness」
            nearer, name = self._narrow(code, side)
            if nearer:
                self._names[nearer], code = name, nearer
        return f"G81.9{bones.palsied_side(clause[max(start - 14, low):end], lefty) or bones.palsied_side(clause[start:high], lefty) or '0'}" if code == "G81.90" else code

    def _elsewhere(self, one: Any, told: Sequence[tuple[str, str]], levels: Mapping[str, str]) -> Any:
        """診斷沒寫哪一側、哪一節，整份病歷寫的同一個關節都是同一側：用那一側（「R't knee pain」＋「OA knee」）。"""
        if one.unsure or one.code[0] not in "GM":
            return one
        if one.code[:2] in ("M4", "M5"):
            code = self._spine.at(one.code, *levels.values()) if len(levels) == 1 else one.code
            return one._replace(code=code, name=self._names[code]) if code in self._names else one       # 拼出來的沒有名稱：用原來的
        where = bones.SAME_PLACE.get(self._narrow.place(one.code), "").split()
        sides = {side for name, side in told if side and name in where}
        said = {"r": "right", "l": "left", "b": "bilateral"}.get(sides.pop(), "") if len(sides) == 1 else ""
        code, name = self._narrow(one.code, said) if said else ("", "")
        return one._replace(code=code, name=name) if code else one

    def whole_note(self, history: Sequence[str], impression: Sequence[str], clauses: Sequence[str], story: fractures.Story, today: date, make: Callable[..., Any],
                   groups: tuple[list[Any], list[Any], list[tuple[date, Any]], list[tuple[date, Any]]], chosen: set[str], days: Collection[dict[str, date]], early: Collection[tuple[str, str]], skin: bool = False) -> tuple[list[Any], list[Any], list[tuple[date, Any]], list[tuple[date, Any]]]:
        """整份病歷讀完之後：中風後遺症、病史重複說的同一個傷、別處才寫的左右。回傳改好的四組（其他、一直有的、有日期的、要問的）。"""
        others, always, dated, aside = groups
        after, one_kind = ([], True) if skin else bones.after_stroke(history, impression, story.lefty, today.year)
        if after:                               # 以前中風留下的偏癱、失語：用後遺症的代碼，不另外寫中風、偏癱
            others, always = ([one for one in group if not _STROKE_LEFT.match(one.code)] for group in (others, always))
            dated, aside = ([(day, one) for day, one in group if not _STROKE_LEFT.match(one.code) or one.doubt == DENIED] for group in (dated, aside))
            latest = max((day for table in days for day in table.values()), default=date.min)
            for code, text in after:
                if one_kind:
                    others.append(make(code, self._names[code], text, False))
                    chosen.add(code)
                    for table in days:
                        table[code] = latest
                else:
                    aside.append((latest, make(code, self._names[code], text, False, doubt=DOUBTFUL, quote=text)))
        now = {code for clause in impression for one in injuries.find(clause, story) for code in one.codes} & self.hurts
        if any(_POISON.match(code) and code[:5] != "T50.9" for code in now):        # 病史只寫「drug overdose」，診斷欄寫了是哪一種藥
            dated, always, others = [each for each in dated if each[1].code[:4] != "T50."], [one for one in always if one.code[:4] != "T50."], [one for one in others if one.code[:4] != "T50."]
        if now & chosen:                        # 病史重複說同一個骨折，寫得比較籠統
            again = [(day, one) for day, one in (*dated, *((date.min, one) for one in always)) if one.code in self.hurts and one.code not in now and (one.code, one.text) in early]
            dated, always = [each for each in dated if each not in again], [one for one in always if (date.min, one) not in again]
            aside = aside + [(day, one._replace(doubt=DOUBTFUL)) for day, one in again if one.code[:3] not in {code[:3] for code in now}]
        told = [site for clause in clauses for site in injuries.places_in(clause)]
        levels = {where: clause for clause in clauses if (where := bones.region(clause)[0])}
        closer = {one.code: new for one in (*others, *always) if one.code in chosen and (new := self._elsewhere(one, told, levels)).code != one.code}
        if closer:
            others, always = ([one._replace(code=closer[one.code].code, name=closer[one.code].name) if one.code in closer else one for one in group] for group in (others, always))
            others = [one for n, one in enumerate(others) if one.code not in {before.code for before in others[:n]}]
            chosen |= {one.code for one in closer.values()}
            for table in days:
                table |= {new.code: max(table[old], table.get(new.code, date.min)) for old, new in closer.items() if old in table}
        return others, always, dated, aside

    @staticmethod
    def only_aches(found: Iterable[Any], chosen: Collection[str], asked: Iterable[Any], early: Collection[tuple[str, str]]) -> list[Any]:
        """病史的腰痛、膝痛：診斷欄已經寫了是什麼病（或列出來在問），不必帶。"""
        found = list(found)
        named = [*(one.code for one in found if one.code in chosen), *(one.code for one in asked if one.doubt == DOUBTFUL and (one.code, one.text) not in early)]
        return [one for one in found if _ACHES.match(one.code) and one.code not in chosen] if any(_SITED.match(code) and not _ACHES.match(code) for code in named) else []
