"""今天來做什麼：健檢、打疫苗、癌症篩檢、跌倒、過重、體重減輕（家醫與老年）。勾了這一科才認。

這些說法一般病歷到處都有（衛教、「去年打過」「拒打」），所以要逗號之間的整段就是在說這件事才算；多一個不認得的字就不算。
"""
from __future__ import annotations

import re

NAME = "家醫與老年"

_DONE = r"(?:\s*(?:today|given|done|normal|接種|施打|注射|今日|今天|完成|#?\s*\d(?:st|nd|rd|th)?\s*(?:dose|shot)|(?:1st|2nd|3rd|first|second|third|booster) dose|第[一二三四1-4]劑))*"
_VACCINES = (r"(?:influenza|flu|covid(?:-?19)?|pneumococcal|pneumonia|PCV\s?\d*|PPV\s?\d*|PPSV\s?23|(?:recombinant )?(?:herpes )?zoster|shingles|shingrix|HPV|gardasil(?: 9)?|yellow fever|typhoid|JE|Japanese encephalitis|meningococcal|dengue|tdap|tetanus|hepatitis [AB]|HBV|HAV|MMR|varicella|rabies|RSV"
             r"|公費|流感|新冠(?:肺炎)?|肺炎鏈球菌|帶狀[皰疱]疹|子宮頸癌?|[AB]型?肝炎?|破傷風|麻疹|水痘|狂犬病)")
_SCREEN = r"(?:\s*(?:screening|screen|篩檢))"
#: 代碼：整段的寫法（官方英文索引：Examination, annual／Vaccination／Screening, neoplasm, …／Falls／Overweight／Tobacco, use）
_WHOLE = tuple((code, re.compile(rf"(?:{text}){_DONE}", re.I)) for code, text in (
    ("Z00.00", r"(?:(?:adult|annual|general|routine|periodic|elderly)\s+)*(?:health|physical|medical)\s+(?:exam(?:ination)?|check-?\s?up)|(?:annual |routine |general )?check-?\s?up|成人(?:預防保健|健檢|健康檢查)|(?:老人|年度|例行|全身)?(?:健檢|健康檢查)|(?:routine |annual )?health check"),
    ("Z00.129", r"well[- ](?:baby|child)(?:\s+(?:exam(?:ination)?|check-?\s?up|check|care|visit|clinic))?|健兒門診|兒童(?:預防保健|健檢|健康檢查)"),
    ("Z23", rf"(?:(?:seasonal|annual|adult)\s+)*{_VACCINES}\s*(?:vaccin(?:e|ation)|immuni[sz]ation|shot|疫苗)(?!(?<=(?i:flu vaccine))\s*(?:done|completed))|(?:for |here for |來打|施打|接種)?(?:vaccination|immuni[sz]ation|打疫苗|疫苗接種)|(?:來打|施打|接種)\s*{_VACCINES}\s*疫苗"),
    ("Z12.11", rf"(?:colon|colorectal|CRC|大腸(?:直腸)?)\s*(?:cancer|癌)?{_SCREEN}(?:\s*[(（]?(?:i?FOBT|FIT|colonoscopy|糞便潛血)[)）]?)?"),
    ("Z12.4", rf"(?:cervi(?:x|cal)|子宮頸)\s*(?:cancer|癌)?{_SCREEN}|(?:routine )?pap(?:\s*smear)?{_SCREEN}?|子宮頸抹片(?:檢查)?"), ("Z12.31", rf"(?:screening|routine) mammogra(?:m|phy)|mammogra(?:m|phy){_SCREEN}|乳房攝影篩檢"),
    ("Z12.5", rf"prostate cancer{_SCREEN}|攝護腺癌篩檢"), ("Z12.2", rf"lung cancer{_SCREEN}(?: LDCT)?|肺癌篩檢"), ("Z12.81", rf"oral (?:cavity )?cancer{_SCREEN}|口腔癌篩檢"), ("Z13.31", rf"depression{_SCREEN}|憂鬱症?篩檢"), ("Z13.820", rf"osteoporosis{_SCREEN}|骨[質鬆]+症?篩檢"),
    ("R29.6", r"(?:repeated|recurrent|frequent|multiple)\s+falls?|falls?,? (?:repeated|recurrent)|反覆跌倒|經常跌倒|常跌倒"), ("Z91.81", r"(?:history|h/o|hx) of (?:a )?falls?(?:ing)?|跌倒史"),
    ("E66.3", r"overweight(?:\s*[(（]?BMI\s*:?\s*2[4-9](?:\.\d+)?[)）]?)?|(?:體重)?過重"), ("Z72.0", r"(?:current )?tobacco use|smoking habit"), ("R63.4", r"(?:unintentional |unexplained |abnormal |significant )?(?:body )?(?:weight|BW) loss(?: (?:of )?\d+(?:\.\d+)? ?kg)?(?: (?:in|for|over|within) (?:the (?:past|last) )?\d+ ?(?:months?|weeks?|M|mo))?|體重(?:減輕|下降)(?: ?\d+(?:\.\d+)? ?(?:kg|公斤))?"),
    ("R19.5", r"(?:i?FOBT|FIT|stool OB|糞便潛血)\s*(?:positive|[(（]\+[)）]|\+|陽性)"),
    ("R54", r"(?:geriatric )?frailty(?: syndrome)?|frail elderly|衰弱症?"), ("Z74.01", r"bed-?\s?ridden(?: status)?|長期臥床")))
CODES = tuple(code for code, _pattern in _WHOLE)
_BEFORE = re.compile(r"\s*(?:(?:A|P|CC|imp(?:ression)?|dx|assessment|plan|診斷|評估)\s*[:：]\s*)?(?:\d{1,2}[.)]\s*)?", re.I)
_PIECES = re.compile(r"[,，、;；+&()（）]|\band\b|\b(?=for )")


def found(clause: str) -> list[tuple[int, int, str]]:
    """（從哪裡, 到哪裡, 代碼）。"""
    marks = [(m.start(), m.end()) for m in _PIECES.finditer(clause)]
    pieces = [(0, len(clause)), *zip([0, *(b for _a, b in marks)], [*(a for a, _b in marks), len(clause)], strict=True)]
    terms = []
    for a, b in pieces:
        a = _BEFORE.match(clause, a, b).end()  # type: ignore[union-attr]
        written = clause[a:b].rstrip()
        if code := next((code for code, pattern in _WHOLE if pattern.fullmatch(written)), ""):
            terms.append((a, a + len(written), code))
    return list(dict.fromkeys(terms))
