"""培養出來的細菌：旁邊有它造成的感染時，用「病原」的代碼（B95、B96），排在那個感染後面。

使用者定案（2026-12-30）：MRSA 直接勾，其他細菌只列出來；帶菌（carrier、colonization）不是感染。
官方：A49.- 是「感染在哪裡不知道」的細菌感染；知道是哪裡的感染，寫那個感染，再加 B95–B97。
"""
from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from typing import TYPE_CHECKING

from .phrases import DOUBTFUL
from .quick import rule

if TYPE_CHECKING:
    from .notes import Finding

MRSA = "B95.62"
#: 細菌造成的、代碼裡沒有寫是哪一種菌的感染
_INFECTED = rule(r"L0[0-8]\.|L30\.3|L73\.[089]|E1[013]\.6[29]|T81\.4|T8[2-5]\.[5-7]|M00\.[289]|M46|M65\.[01]|M71\.[01]|M72\.6|M86|N10|N30|N34|N39\.0|N41|N49|N61|N7[0-6]|H00|H01\.0|H05\.0|H60|H66|J01|J32|J36|J39\.0|K61|K65|O86|O91|I33|G06")
#: 菌名 → 病原代碼。只有大寫縮寫、又可能是別的意思的（GAS、GBS、VRE、KP），旁邊要寫到培養
_GERMS = tuple((code, rule(said, flags)) for code, said, flags in (
    (MRSA, r"\bMRSA\b|\bORSA\b|methicillin[- ]resistant s(?:\.|taph\w*) ?aureus", re.I),
    ("B95.61", r"\bMSSA\b|\bOSSA\b|methicillin[- ]susceptible s(?:\.|taph\w*) ?aureus|\bS(?:taph(?:ylococcus)?)?\.? ?aureus\b|金黃色葡萄球菌", re.I),
    ("B95.7", r"\bCo?NS\b|\bS(?:taph(?:ylococcus)?)?\.? ?(?:epidermidis|lugdunensis|haemolyticus)\b|coagulase[- ]negative staph\w*", 0),
    ("B95.0", r"\bgroup A strep\w*|\bS(?:trep(?:tococcus)?)?\.? ?pyogenes\b", re.I), ("B95.0", r"\bGAS\b", 0),
    ("B95.1", r"\bgroup B strep\w*|\bS(?:trep(?:tococcus)?)?\.? ?agalactiae\b", re.I), ("B95.1", r"\bGBS\b", 0),
    ("B95.2", r"\benterococc\w+|\bE\.? ?faec(?:alis|ium)\b", re.I), ("B95.2", r"\bVRE\b", 0),
    ("B96.5", r"\bpseudomonas\b(?! (?:fluorescens|putida))|\bP\.? ?aeruginosa\b|綠膿桿菌", re.I),
    ("B96.20", r"\bE\.? ?coli\b|escherichia coli|大腸桿菌", re.I), ("B96.1", r"\bklebsiella\b|\bK\.? ?pneumoniae\b|克雷[伯白]氏?菌", re.I),
    ("B96.4", r"\bproteus\b|\bP\.? ?mirabilis\b", re.I), ("B96.6", r"\bbacteroides\b|\bB\.? ?fragilis\b", re.I),
))
CODES = tuple(dict.fromkeys(code for code, _said in _GERMS))
#: 還沒有報告、在問、沒有長、以前的、只是用藥考慮到的、帶菌的
_NOT_FOUND = rule(r"pending|\bpend\b|r/o|rule out|[?？]|\b(?:no|not|without|neg(?:ative)?|deny|denied|cover\w*|screen\w*|carrier|carriage|coloni\w+|decoloni\w+|contact|history|hx|h/o|previous\w*|prior|resist\w*|vaccin\w*|if|suspect\w*|possible|probable|risk)\b|[(（]\s*[-−]\s*[)）]|陰性|沒有|無|未|待|等報告|懷疑|疑似|帶[原菌]|移生|以前|曾|病史|避免|預防|篩檢|若", re.I)
#: 前面說了「沒有」「懷疑」「藥要蓋到」：管到後面的菌名
_BEFORE_IT = rule(r"(?:\b(?:no|not|without|deny|denied|r/o|rule out|cover\w*|suspect\w*|screen\w*|if)\b|懷疑|疑似|沒有|無)[^.;；。]{0,30}$", re.I)
_MAY_BE_MORE = rule(r"methicillin[- ]resistant", re.I)
_CULTURED = rule(r"cultur\w*|\bC/S\b|\bcx\b|c/s|培養|\bgrew\b|\bgrowth\b|\bpus\b|\bswab\b|\bgram stain", re.I)


def _found_in(lines: Sequence[str]) -> list[tuple[str, str, str]]:
    """哪幾種菌、寫的字、那一句。"""
    said: list[tuple[str, str, str]] = []
    for line in lines:
        for code, germ in _GERMS:
            m = germ.search(line)
            if not m or _BEFORE_IT.search(line[:m.start()]):
                continue
            start, stop = max(line.rfind(mark, 0, m.start()) for mark in ",，、") + 1, min((at for mark in ",，、" if (at := line.find(mark, m.end())) >= 0), default=len(line))
            if _NOT_FOUND.search(_MAY_BE_MORE.sub("", line[start:stop])):
                continue
            if code not in {one for one, _text, _line in said} and (not re.fullmatch(r"GAS|GBS|VRE|Co?NS", m[0]) or _CULTURED.search(line)) and not (code == "B95.61" and re.search(r"\bMRSA\b", line, re.I)):
                said.append((code, m[0], line.strip()))
    return said


def settle(found: list[Finding], doubtful: list[Finding], lines: Sequence[str], names: Mapping[str, str], have: Collection[str], blank: Finding) -> tuple[list[Finding], list[Finding]]:
    """`lines`：這一次寫的每一句。沒有勾到感染就不動。"""
    sites = [one for one in found if not one.spare and not one.unsure and _INFECTED.match(one.code)]
    if not sites and not any(_INFECTED.match(code) for code in have):
        return found, doubtful
    seen = _found_in(lines)
    for one in [one for one in found if one.code in ("A49.01", "A49.02") and not one.unsure and not one.spare]:         # 知道是哪裡的感染：不用「部位不明」
        code = "B95.61" if one.code[-1] == "1" else MRSA
        if all(other != code for other, _text, _line in seen):       # 以前的、「cover MRSA」：不是這一次長出來的
            found = [each._replace(spare=True) if each is one else each for each in found]
            continue
        found = [one._replace(code=code, name=names[code]) if each is one else each for each in found if each.code != code]
    for code, text, line in seen:
        doubtful = [one for one in doubtful if not (code == MRSA and one.code == "A49.02" or code == "B95.61" and one.code == "A49.01")]
        if code in have or any(one.code == code or one.code[:3] in ("B95", "B96") and one.text == text for one in found):
            continue
        if code == MRSA:
            doubtful = [one for one in doubtful if one.code != code]
            found = [*found, blank._replace(code=code, name=names[code], text=text)]
        elif all(one.code != code for one in doubtful):
            doubtful = [*doubtful, blank._replace(code=code, name=names[code], text=text, doubt=DOUBTFUL, quote=line[:60])]
    last = max((n for n, one in enumerate(found) if one in sites), default=-1)
    early = [one for one in found[:max(last, 0)] if one.code[:3] in ("B95", "B96") and not one.spare and not one.unsure]
    if early:                                                       # 官方：先寫感染，再寫是哪一種菌
        found = [*(one for one in found[:last + 1] if one not in early), *early, *found[last + 1:]]
    return found, doubtful
