"""病歷裡每一段文字是哪一天寫的。"""
from __future__ import annotations

import re
from calendar import monthrange
from collections.abc import Iterable, Sequence
from datetime import date

from .quick import rule

#: 接續編號、沒寫日期的項目：列出來（「沒有寫日期」），但不先勾
ITEM_DAY = date.min.replace(day=2)
_DATE = rule(r"[(\[]?\s*(?<!\d)(20\d\d|1[0-3]\d|9\d)\s*([/.\-])\s*(?P<month>\d{1,2})\s*\2\s*(?P<day>\d{1,2})(?!\d)\s*[)\]]?")
_EIGHT_DIGITS = rule(r"^[ \t]*[(\[]?(20\d\d)(?P<month>[01]\d)(?P<day>[0-3]\d)(?!\d)[)\]]?", re.M)      # 一行開頭的「20260122」
_INSIDE = rule(r"(?:\b(?:on|since|at|from|until|till|by|before|after|to)|[於从從自至到~～\-])\s*$", re.I)    # 句子裡提到的日期
_NOTE_BEGINS = rule(r"\s*[:：]?\s*(?:[SOAP]|imp|dx)\s*[:：]", re.I)
#: 一行開頭的編號：「8. r/o nevus sebaceous」。標題後面只認「1.」（「A: 1. acne」是一串的開頭），時間「14:30.」不算
_ITEM = rule(r"(?:^[ \t]*|(?<!\d)[:：][ \t]*(?=1[.、)]))(\d{1,2})[.、)](?!\d)", re.M)
_STOPPED = rule(r"[.。;；]\s*$")                                 # 「rash subsided. 2026/12/18 掉髮」：同一行接著寫下一次
_NUMBER = rule(r"[ \t]*\d{1,2}[.、)](?!\d)")

_Mark = tuple[int, int, date]


_MONTHS = {name: n for n, name in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_MONTH = rf"(?P<name>{'|'.join(_MONTHS)})[a-z]*\.?"
#: 其他有寫年份的寫法：「115年12月4日」「12/24/2026」「Dec 15, 2026」「15 Dec 2026」，一行開頭的「1151103」
_OTHERS = tuple(rule(pattern, re.I | re.M) for pattern in (
    r"[(\[]?(?<!\d)(?P<year>20\d\d|1[0-3]\d)\s*年\s*(?P<month>\d{1,2})\s*月\s*(?P<day>\d{1,2})\s*日?[)\]]?", r"[(\[]?(?<![\d/])(?P<month>\d{1,2})/(?P<day>\d{1,2})/(?P<year>20\d\d)(?!\d)[)\]]?",
    rf"\b{_MONTH}\s*(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s*(?P<year>20\d\d)\b", rf"(?<!\d)(?P<day>\d{{1,2}})\s+{_MONTH}\s*,?\s*(?P<year>20\d\d)\b",
    r"(?<![\d/])(?P<day>(?:1[3-9]|2\d|3[01]))/(?P<month>\d{1,2})/(?P<year>20\d\d)(?!\d)", r"^[ \t]*[(\[<]?(?P<year>2\d)/(?P<month>\d{1,2})/(?P<day>\d{1,2})(?![\d/])[)\]>]?",
    r"^[ \t]*[(\[]?(?P<year>1[0-3]\d)(?P<month>[01]\d)(?P<day>[0-3]\d)(?!\d)[)\]]?"))
#: 沒寫年份的「12/17」「12月17日」，沒寫哪一天的「2024/10」：很像分數、血壓，所以只認一行開頭的，和同一行後面接著寫的
_NOT_A_DAY = r"(?!\s*(?:[/%#*x×.\-]\s?\d|%|#|(?:tab|pill|cap|dose|strength|of|mg|ml|cc|hs|q[dow]|bid|tid|wks?|weeks?|days?|months?)\b|(?:包(?!皮)|[顆粒量次週周天個劑分])))"
_SHORT = re.compile(rf"[(\[]?(?<![\d/.\-])(?:(?P<month>\d{{1,2}})(?:/|\s*月\s*)(?P<day>\d{{1,2}})(?![\d/.])\s*日?|(?P<year>20\d\d|1[0-3]\d)[/.](?P<only>\d{{1,2}})(?![\d/.\-])){_NOT_A_DAY}[)\]]?")
_AGE = rule(r"[ \t]*[-*•<]?\s*(?:(?:OPD|ER|F/?U|follow[- ]?up|(?:visit |clinic |OPD )?date(?: of visit)?|visit|(?:就診|看診|門診|初診|複診|回診)?日期?|(?:就診|看診)|門診|初診|複診|回診|第.{1,2}次(?:門診)?|#)\s*#?\d{0,2}\s*[:：.]?\s*[(（<]?)?(?:\d{1,2}\s*(?:y\s*/?\s*o|yrs?|歲|m\s*/\s*o)\W*)?", re.I)
_SEPARATED = rule(r"(?:[.。;；,，]|-{2,}|-+>|→|←|\|)\s*$")
#: 這些字後面的日期、分數是在說別的事
_ABOUT = rule(r"(?:\b(?:on|since|at|from|until|till|by|before|after|to|last|next|visit|op|surgery|bx|biopsy|excision|LMP|EDC|MC|RTC|NRS|VAS|IGA|BP|MP|VA|score|scale|power|strength|pain)|[於從从自至到~～]|上次|下次|預約|改約|回診|約)[\s:：]*$", re.I)
_HALVES = frozenset((2, 3, 4, 5, 10))
#: 「3/4 better」是好了四分之三
_SHARE = rule(r"[)\]]?\s*(?:better|improv|resol|clear|heal|remain|left|的|好)", re.I)
#: 「1/6 拆線」「8/6 回診」：還沒到的那一天要做的事
_TO_COME = rule(r"[)\]]?\s*(?:回診|拆線|手術|開刀|切片|看報告|預約|RTC|f/?u\b|op\b|OPD\b|return|appointment|remove stitch|stitch)", re.I)


def _next_one(today: date, month: int, day: int) -> date | None:
    """接下來的那一個幾月幾日；年底寫的「1/6」是明年。"""
    soon = _on(today.year, month, day)
    return soon if soon is None or soon > today else _on(today.year + 1, month, day)


def _on(year: int, month: int, day: int) -> date | None:
    """兩位數的年份：90 以上是民國（98 年），其他是西元（26 年）。"""
    try:
        return date(year + (2000 if year < 90 else 1911 if year < 1000 else 0), month, day)
    except ValueError:
        return None


def _month_of(match: re.Match[str]) -> int:
    kind = match.groupdict()
    return _MONTHS[kind["name"].lower()] if kind.get("name") else int(kind["month"])


def _without_year(match: re.Match[str], today: date) -> date | None:
    """「12/17」是最近過去的那一個 12/17；「2024/10」當成那個月 1 日。"""
    if match["only"]:
        return _on(int(match["year"]), int(match["only"]), 1)
    day = _on(today.year, int(match["month"]), int(match["day"]))
    return _on(today.year - 1, int(match["month"]), int(match["day"])) if day and day > today else day


def _just_before(text: str, line: int, start: int) -> str:
    """這個日期前面的幾個字。上面的規則只看最後一個詞和它後面的空白；整份病歷寫成一行時，不必每個日期都從頭讀。"""
    word = start
    while word > line and (text[word - 1].isspace() or text[word - 1] in ":："):
        word -= 1
    return text[max(line, word - 20):start]


def dates(text: str, today: date) -> list[_Mark]:
    """每一段紀錄開頭的日期：（從哪裡, 到哪裡, 哪一天）。「on (2021/4/7)」是句子裡提到的，不算。"""
    whole = [(m, _on(int(m[1]), int(m["month"]), int(m["day"]))) for one in (_DATE, _EIGHT_DIGITS) for m in one.finditer(text)]
    whole += [(m, _on(int(m["year"]), _month_of(m), int(m["day"]))) for one in _OTHERS for m in one.finditer(text)]
    short = [(m, _without_year(m, today)) for m in _SHORT.finditer(text)]
    visits = {text.rfind("\n", 0, m.start()) for m, _day in short                 # 這份病歷一行一行用「12/20」開頭記日期
              if m["day"] and int(m["day"]) not in _HALVES and _AGE.fullmatch(text, text.rfind("\n", 0, m.start()) + 1, m.start())}
    found: list[_Mark] = []
    begun = -1                                  # 開頭就是日期的那一行，從哪裡開始
    for match, day in sorted([*whole, *short], key=lambda one: (one[0].start(), -one[0].end())):
        if day is None or day > today or found and match.start() < found[-1][1]:
            continue
        start = match.start() + len(match[0]) - len(match[0].lstrip())
        line = text.rfind("\n", 0, start) + 1
        first, before = bool(_AGE.fullmatch(text, line, start)), _just_before(text, line, start)
        if match.re is _SHORT:                                  # 要認得是同一條規則，所以它不用 `rule`
            fraction = bool(match["day"]) and int(match["day"]) in _HALVES and int(match["month"]) < int(match["day"]) and (today - day).days > 92 and not (first and visits and not _SHARE.match(text, match.end()))
            coming = bool(match["day"]) and (not first or bool(_TO_COME.match(text, match.end()))) and (soon := _next_one(today, int(match["month"]), int(match["day"]))) is not None and 0 < (soon - today).days < 120       # 「12/20 op, 12/27 拆線」：還沒到的那一天是預約
            marked = not fraction and not coming and (first or begun == line and not _ABOUT.search(before) and abs((found[-1][2] - day).days) < 370 and (bool(_SEPARATED.search(before)) or text[start - 1].isspace() and _yearless(text, line)))
        else:
            marked = first or match[0].lstrip()[:1] in "([" or bool(_NOTE_BEGINS.match(text, match.end()) or _STOPPED.search(before)) or begun == line and not _ABOUT.search(before)
            marked = marked and not _INSIDE.search(before)
        if marked:
            found.append((match.start(), match.end(), day))
            begun = line if first else begun
    return found


def _yearless(text: str, line: int) -> bool:
    """這一行開頭的日期也沒寫年份：後面空一格又寫的「12/22」才算下一次。"""
    age = _AGE.match(text, line)
    return bool(age and _SHORT.match(text, age.end()))


def three_months_before(day: date) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - 3, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def _own_day(text: str, start: int, marks: Sequence[_Mark]) -> date | None:
    """這一項自己的紀錄裡最近的一天：「1. acne (2026/12/7) improved」的 acne 算那一天寫的。"""
    stop = next((m.start() for m in _ITEM.finditer(text, start) if m.start() == 0 or "\n" in text[m.start() - 1:m.start() + 1]), len(text))
    return max((day for begin, end, day in marks if start <= begin < stop and not _NUMBER.match(text, end)), default=None)


def entries(text: str, today: date) -> Iterable[tuple[date | None, str]]:
    """每一段文字是哪一天寫的。編號接續前面的下一項沒寫日期時，不算在上一項的舊日期裡（`ITEM_DAY`）。"""
    marks = dates(text, today)
    if not marks:
        yield None, text
        return
    since = three_months_before(today)
    last = 0                                    # 編號寫到第幾項
    undated = False                             # 這一串編號是不是從沒有日期的地方開始的
    stops = [start for start, _end, _day in marks[1:]] + [len(text)]
    for day, at, stop in ((None, 0, marks[0][0]), *((day, end, stop) for (_start, end, day), stop in zip(marks, stops, strict=True))):
        body = text[at:stop]
        begin, when = 0, day
        for item in _ITEM.finditer(body):
            number = int(item[1])
            if not last or number <= last or number == 1:           # 重新從頭編號：這一串是這一天寫的
                undated = day is None
            last = number
            beside = day is not None and item.start() == 0 and text[at - 1] != "\n"      # 日期就寫在這一項前面、同一行
            new = day
            if undated and not beside:                              # 標題沒寫日期：看這一項自己的紀錄；沒有的話不算在上一項的舊日期裡
                new = _own_day(text, at + item.end(), marks) or (ITEM_DAY if day and day < since else day)
            if new != when:
                line = body.rfind("\n", 0, item.start()) + 1          # 連同前面的標題一起，不拆開「A:」
                yield when, body[begin:max(begin, line)]
                begin, when = max(begin, line), new
        yield when, body[begin:]
