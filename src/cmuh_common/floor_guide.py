"""院內哪個地方在哪一棟、幾樓：用護理站縮寫、診間號碼、中文或英文名稱查。

樓層資料來自醫院網站（`floor_guide_data.py`）；網站沒有寫的護理站縮寫放在 `WARDS`。
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import NamedTuple

from cmuh_common.floor_guide_data import PLACES

#: 護理站縮寫 → 棟別、樓層、名稱。網站上只有少數縮寫，其餘由使用者提供
WARDS: dict[str, tuple[str, str, str]] = {}

#: 住院系統有這些護理站，但還不知道在哪裡。知道之後加進 `WARDS`，這裡就不必留
UNPLACED = frozenset("DIAN ED-P MCU2 NB OICU PORA RCC3 RCU1 RCU2 RCW RCW1 RCW2 RCW3 SVHC VIP".split())

#: 常見的英文縮寫 → 名稱裡的字
_SAYS = {
    "ICU": "加護病房", "SICU": "(第一|第二)外科加護|SURGICAL INTENSIVE", "NICU": "新生兒與兒童加護", "PICU": "新生兒與兒童加護",
    "NSICU": "神經外科加護", "NSCU": "神經外科加護", "SNCU": "腦中風暨神經重症", "SCU1": "第一外科加護", "SCU2": "第二外科加護", "NCU": "神經.*加護", "SBR": "新生兒中重度", "BICU": "燒燙傷", "BURN": "燒燙傷", "RCC": "亞急性呼吸照",
    "ER": "急診室", "ED": "急診室", "BR": "嬰兒室", "CATH": "心導管室", "OR": "手術室", "POR": "恢復室", "PACU": "恢復室", "DR": "產房", "HD": "血液透析", "PD": "腹膜透析", "洗腎": "血液透析",
    "MRI": "磁振造影|MRI", "CT": r"電腦斷層|\bCT\b", "PET": "正子", "PFT": "肺功能", "EKG": "心電圖", "ECG": "心電圖", "EEG": "腦波", "EMG": "肌電圖",
    "PES": "內視鏡", "GI": "內視鏡|GI ENDOSCOPY", "RT": "放射腫瘤|光子刀", "抽血": "抽血", "繳費": "批價", "掛號": "掛號", "太平間": "往生室", "安寧": "緩和醫療", "停車": "停車場",
    "超商": "CONVENIENCE",
}


class Place(NamedTuple):
    building: str
    letter: str         # A–K 棟；沒有編號的是空字串
    floor: str          # 給人看的樓層：「10 樓」「地下 1 樓」「5–8 樓」
    name: str
    levels: tuple[int, ...]     # 地下是負的

    @property
    def key(self) -> str:
        """棟別；沒有編號的用名稱。"""
        return self.letter or self.building

    @property
    def short(self) -> str:
        return (f"{self.letter} 棟 " if self.letter else f"{self.building[:2]} ") + self.floor

    @property
    def where(self) -> str:
        return (f"{self.letter} 棟 {self.building}" if self.letter else self.building) + f"　{self.floor}"


class _Entry(NamedTuple):
    place: Place
    text: str                   # 比對用：全形轉半形、大寫
    codes: frozenset[str]       # 括號裡的縮寫、診間號碼


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).upper().replace("哺(集)乳", "哺集乳").replace("〜", "~").strip()


def _levels(floor: str) -> tuple[int, ...]:
    ends = [int(number) * (-1 if below else 1) for below, number in re.findall(r"(B?)(\d+)", floor)]
    return tuple(range(min(ends), max(ends) + 1))


def _spoken(floor: str) -> str:
    levels = sorted(map(abs, _levels(floor)))
    return ("地下 " if floor.startswith("B") else "") + "–".join(dict.fromkeys(map(str, (levels[0], levels[-1])))) + " 樓"


def _codes(name: str) -> frozenset[str]:
    found: set[str] = set()
    for inside in re.findall(r"\(([^()]*)\)", name):
        for first, last in re.findall(r"(J?\d{3})(?:\s*[~-]\s*(J?\d{3}))?", inside):
            head, low = first.rstrip("0123456789"), first.lstrip("J")
            found.update(f"{head}{number:03d}" for number in range(int(low), int((last or first).lstrip("J")) + 1))
        found.update(re.findall(r"\b[A-Z]{2,6}\d?\b|\b[A-Z]\d{2}\b", inside))
    return frozenset(found)


@lru_cache(maxsize=1)
def _entries() -> tuple[_Entry, ...]:
    made = []
    for building, letter, floor, name in PLACES:
        shown = re.split(r"(?<=[一-鿿)])\s*(?=[A-Z]{2}|[A-Z][a-z]|[A-Z]-[A-Z]{2})", name, maxsplit=1)[0].strip()          # 只留中文
        text = _clean(name)
        text += " 哺乳室" if "哺集乳" in text else ""
        codes = _codes(text)
        short = sorted(code for code in codes if re.fullmatch(r"[A-Z]{3,5}\d?", code) and code not in shown.upper())
        if short and re.search("病房|碎石", shown):             # RCC1、MICU：查的時候最想看到的就是縮寫
            shown += f"（{'、'.join(short)}）"
        made.append(_Entry(Place(building, letter, _spoken(floor), shown, _levels(floor)), text, codes))
    for code, (letter, floor, name) in WARDS.items():
        building = next(row[0] for row in PLACES if row[1] == letter)
        made.append(_Entry(Place(building, letter, _spoken(floor), f"{name}（{code}）", _levels(floor)), _clean(f"{code} {name}"), frozenset({_clean(code)})))
    return tuple(made)


def find(query: str) -> list[Place]:
    """最可能的在前面；找不到就是空的。"""
    asked = _clean(query)
    if not any(map(str.isalnum, asked)):
        return []
    code = re.sub(r"[\s-]|診間?$|護理站$|病房$", "", asked)
    entries = _entries()
    exact = [one for one in entries if code in one.codes]
    if exact:
        return _places(exact)
    spot = re.fullmatch(r"([A-K])棟?(?:(B?)(\d{1,2})(?:F|樓)?)?", code)
    if spot:                                                                        # 「C15」「H棟3樓」「H棟」
        level = int(spot[3] or 0) * (-1 if spot[2] else 1)
        return _on(level, [one for one in entries if one.place.letter == spot[1]])
    named = re.fullmatch(r"(\D{2,}?)(?:(地下|B)?(\d{1,2})(?:F|樓))?", code)
    if named and any(named[1] == one.place.building for one in entries):
        level = int(named[3] or 0) * (-1 if named[2] else 1)
        return _on(level, [one for one in entries if one.place.building == named[1]])
    if code in _SAYS:
        return _places([one for one in entries if re.search(_SAYS[code], one.text)])
    words = asked.split()
    return _places(sorted((one for one in entries if all(_has(one.text, word) for word in words)),
                          key=lambda one: not one.text.startswith(words[0])))


def awaiting(query: str) -> str:
    """查的是住院系統裡有、但還沒有位置的護理站：回傳它的縮寫；不是就是空的。"""
    code = re.sub(r"\s|護理站$|病房$", "", _clean(query))
    return code if code in UNPLACED - WARDS.keys() else ""


def _on(level: int, entries: list[_Entry]) -> list[Place]:
    """同一棟裡某一層的地點（0 是整棟）。「C15」就寫 15 樓，不寫 14–18 樓；病房排前面。"""
    if not level:
        return _places(entries)
    there = [one.place._replace(floor=_spoken(f"{'B' if level < 0 else ''}{abs(level)}F"), levels=(level,))
             for one in entries if level in one.place.levels]
    return sorted(dict.fromkeys(there), key=lambda place: "病房" not in place.name)


def _has(text: str, word: str) -> bool:
    return re.search(rf"(?<![A-Z0-9]){re.escape(word)}", text) is not None if word.isascii() else word in text


def _places(entries: list[_Entry]) -> list[Place]:
    return list(dict.fromkeys(one.place for one in entries))


def spot(key: str, level: int) -> str:
    """查「這一棟這一層」要打的字：「C15」「HB1」「國際醫療教研服務中心 地下1樓」。"""
    if len(key) == 1:
        return f"{key}{'B' if level < 0 else ''}{abs(level)}"
    return f"{key} {'地下' if level < 0 else ''}{abs(level)}樓"


@lru_cache(maxsize=1)
def buildings() -> tuple[tuple[str, str, frozenset[int]], ...]:
    """每一棟的（代號, 圖上的字, 有資料的樓層），照英文字母排，沒有編號的在最後。"""
    known: dict[str, set[int]] = {}
    for one in _entries():
        known.setdefault(one.place.key, set()).update(one.place.levels)
    return tuple((key, key[:2], frozenset(known[key])) for key in sorted(known, key=lambda key: (len(key) > 1, key)))


def levels() -> list[int]:
    """全院有的樓層，由高到低（醫院沒有 4 樓）。"""
    return sorted({level for _key, _label, known in buildings() for level in known}, reverse=True)
