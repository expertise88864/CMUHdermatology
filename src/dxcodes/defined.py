"""「Hailey-Hailey disease (HHD)」：這份病歷後面的 HHD 就是它，不是高血壓性心臟病。"""
from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from .quick import rule

if TYPE_CHECKING:
    from .phrases import Term

_DEFINED = rule(r"(?<=[A-Za-z])\s*[(（](?P<short>[A-Z][A-Za-z]{0,4}[A-Z])[)）]")
_FAR = 70
#: 括號裡是左右眼、左右側、常用的醫囑或欄位名稱，不是那個病的縮寫
_ORDINARY = frozenset("""OD OS OU RT LT BL BIL BID TID QID QD QOD QN HS AC PC PRN ER ED OP OPD OR ICU ADM MBD POD IV IM PO SC SL FU PH PMH PI PE FH FHX HX DX TX RX SX CC MH AE
                         CT MR MRI US XR CXR ON NO OK NEG POS LAB MED UL LL RUL RLL RML LUL LLL RUQ LUQ RLQ LLQ AP PA""".split())


def _stands_for(short: str, name: str) -> bool:
    """縮寫的每個字母依序是全名裡的字母，第一個是第一個字的開頭；只有兩個字母的，第二個也要是某個字的開頭。"""
    if short.upper() in _ORDINARY:
        return False
    if len(short) == 2 and short[1].lower() not in {word[0].lower() for word in re.findall(r"[A-Za-z]+", name)[1:]}:
        return False
    letters = iter(name.lower())
    return name[:1].lower() == short[0].lower() and all(any(c == letter for letter in letters) for c in short.lower())


def spelled_out(fields: Sequence[tuple[str, str]], known: Callable[[str], Sequence[Term]]) -> list[tuple[str, str]]:
    """每一欄裡的縮寫換成這份病歷自己寫的全名。`known`：一段文字裡有哪些病名。"""
    meant: dict[str, str] = {}
    for _field, text in fields:
        for m in _DEFINED.finditer(text) if "(" in text else ():
            before = re.split(r"[\n,，;；。:：]", text[max(0, m.start() - _FAR):m.start()])[-1]
            full = next((before[a:b] for a, b, entry in known(before) if b == len(before.rstrip()) and " " in before[a:b] and " " not in entry.code), "")
            if full and _stands_for(m["short"], full):
                meant.setdefault(m["short"], full)
    if not meant:
        return list(fields)
    others = rule(rf"(?<![A-Za-z0-9(（/-])(?:{'|'.join(map(re.escape, meant))})(?![A-Za-z0-9)）/-]|\s*[:：])")
    itself = rule("|".join(rf"(?<={re.escape(full)})\s*[(（]{re.escape(short)}[)）]" for short, full in meant.items()))
    return [(field, others.sub(lambda m: meant[m[0]], itself.sub("", text))) for field, text in fields]
