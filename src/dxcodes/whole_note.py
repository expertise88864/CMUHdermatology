"""寫在別的欄位、要和診斷合起來看的事（沒勾皮膚科時）：今天來打化療、中風後的復健、哪一眼、哪一指。

  * 今天注射化療、免疫治療：癌症之外另加 Z51.11、Z51.12（編碼指引 I.C.2.e）。只寫「安排」「上次」的不算。
  * 中風滿四週、診斷寫的是後遺症（偏癱、吞嚥困難、失語）：用 I69，不是急性中風 I63（編碼指引 I.C.9.d）。
  * 診斷沒寫左右，病史和徵候從頭到尾只提到一邊：用那一邊；提到兩邊、或寫 OU，就不猜。
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date
from typing import TYPE_CHECKING

from . import clinics, teeth
from .aftercare import _more
from .quick import rule

if TYPE_CHECKING:
    from .book import Book
    from .notes import Finding

_CHEMO = (r"m?FOLFOX\w*|m?FOLFIRI\w*|FOLFIRINOX|XELOX|CAP(?:E)?OX|GEMOX|R-?CHOP|R-?mini-?CHOP|CHOP|ABVD|BEACOPP|(?-i:EC|AC|TC|TCH|TCHP|PF|EP|GP|GC|DCF|FLOT|CMF|BR)(?=\s*(?:x|#|C\d))|\w{3,}(?:taxel|platin|rubicin|citabine|tecan|mustine|fosfamide|trexed)|taxol|taxotere|carbo|cis|etoposide|"
          r"vincristine|vinorelbine|5-?FU|bortezomib|velcade|azacitidine|vidaza|(?<=C\d )(?-i:AC|EC|TC|TCH|PF|EP|GP)|C/T|chemo(?:therapy)?|化療|化學治療")
_IMMUNE = (r"\w{3,}(?:lizumab|limab|tuzumab|tuximab|cizumab|volumab|tumumab|ratumumab)|nivo(?:lumab)?|pembro|atezo(?:lizumab)?|durva(?:lumab)?|ipi(?:limumab)?|bev|keytruda|opdivo|tecentriq|imfinzi|avastin|herceptin|mabthera|rituxan|erbitux|perjeta|BCG|"
           r"T-?DM1|T-?DXd|enhertu|kadcyla|immunotherapy|(?-i:\bIO\b)|免疫治療")
_NOW = r"(?:\btoday\b|\bnow\b|今[日天]|本次|這次)"
_KINDS = tuple((code, rule(rf"(?<![A-Za-z])(?:{drugs})(?![A-Za-z])(?!\s*(?:[x×]\s?\d+\s*)?(?:done|completed|finished|完成|結束)|\s*[x×]\s?\d)", re.I)) for code, drugs in (("Z51.11", _CHEMO), ("Z51.12", _IMMUNE)))
_TODAY = rule(_NOW, re.I)
#: 「C5」「#4」「第 10 次」：第幾次療程
_CYCLE = rule(r"\bC\d{1,2}(?:D\d{1,2})?\b|#\s?\d{1,2}\b|\bcycle\s*\d|第\s*\d{1,2}\s*次", re.I)
_NOT_GIVEN = rule(r"\b(?:plan\w*|arrang\w*|consider\w*|discuss\w*|prepar\w*|refer\w*|evaluat\w*|before|refus\w*|suggest\w*|after|finished|completed|hold|held|postpone\w*|off|stop\w*|delay\w*|next|lab|blood test|(?<!via )port-?A?)\b|\bs/p\b|安排|考慮|建議|討論|準備|拒絕|評估|結束|完成|暫停|延後|停|下次|抽血", re.I)
_STOPPED = rule(r"\s*(?:but |so |we )?(?:hold|held|postpone|delay|refus|暫停|延後|拒絕|先不|不打|停)", re.I)
_CANCER = rule(r"C(?!44)")


def _put_off(line: str) -> bool:
    """還沒打、不打了。「weekly PF #4 today, NG 討論」：討論的是別的事。"""
    pieces = re.split(r"[,，]", line)
    drugs = [piece for piece in pieces if _TODAY.search(piece) and any(drug.search(piece) for _code, drug in _KINDS)]
    return any(_NOT_GIVEN.search(piece) for piece in drugs) or any(_STOPPED.match(piece) for piece in pieces) if drugs else bool(_NOT_GIVEN.search(line))


def _treatment(visit: clinics.Visit) -> None:
    """「FOLFOX #4 today」「C3D1 today」。"""
    if not any(_CANCER.match(one.code) for one in visit.ticked()):
        return
    lines = [part for line in (*visit.history, *visit.plan) for part in re.split(r"[;；。]", line)]
    given = [line for line in lines if _TODAY.search(line) and not _put_off(line)]
    for code, drug in _KINDS:
        said = next((m for line in given if _CYCLE.search(line) or re.search(rf"{drug.pattern}[^,，]{{0,30}}{_NOW}|{_NOW}[^,，]{{0,30}}{drug.pattern}", line, re.I) for m in drug.finditer(line)), None)
        if said:
            _more(visit, code, None, said[0])


_STROKE_WORD = rule(r"\b(?:stroke|infarct\w*|CVA|ICH|MCA|ACA|PCA)\b|中風|梗塞", re.I)
_LONG_SINCE = rule(r"\b(?:post|after|s/p)[- ]?(?:stroke|CVA)|(?<!\d)\d+\s*(?:months?|mos?|years?|yrs?|個?月|年)\s*(?:ago|前|post|after)?|\bPAC\b|\bchronic stage\b", re.I)
_STILL_ACUTE = rule(r"\bacute\b|急性|\bnew\b|\brecurren\w+|\btPA\b|thrombectomy|\badmi(?:t|ssion)\b|住院", re.I)
_LEFT_BEHIND = ((rule(r"G81\.[019]([1-4])$"), "5"), (rule(r"G81\.[019]0$"), "59"), (rule(r"R13\.1"), "91"), (rule(r"R47\.01$"), "20"), (rule(r"R47\.02$"), "21"), (rule(r"R47\.1$"), "22"), (rule(r"R29\.810$"), "92"), (rule(r"R27\.0$"), "93"))


_ON_DAY = rule(r"(?<!\d)(20\d\d)[/.-](\d{1,2})(?:[/.-](\d{1,2}))?(?!\d)")


def _weeks_ago(line: str, today: date) -> bool:
    """這一句寫的日期已經過了四週。"""
    for m in _ON_DAY.finditer(line):
        try:
            day = date(int(m[1]), int(m[2]), int(m[3] or 28))
        except ValueError:
            continue
        if (today - day).days > 27:
            return True
    return False


def _after_stroke(visit: clinics.Visit, today: date) -> None:
    """「L MCA infarction with R hemiplegia, dysphagia」發病三個月來復健。"""
    stroke = next((one for one in visit.ticked() if one.code[:3] == "I63"), None)
    left = [(one, last) for one in visit.ticked() for pattern, last in _LEFT_BEHIND if pattern.match(one.code)]
    if stroke is None and any(re.search(r"infarct|梗塞|ischemi", line, re.I) and _LONG_SINCE.search(line) for line in visit.lines):       # 「L hemiplegia 10 mo after R MCA infarct」
        stroke = next((one for one in visit.found if one.code[:3] == "I63"), visit.blank)
    if stroke is None or not left or _STILL_ACUTE.search("\n".join(visit.plan)):
        return
    told = [line for line in (*visit.history, *visit.plan) if _STROKE_WORD.search(line)]
    if not any(_LONG_SINCE.search(line) or _weeks_ago(line, today) for line in told):
        return
    for one, last in left:
        visit.change(one, f"I69.3{last + one.code[-1] if last == '5' else last}")
    visit.put_aside(lambda one: one is stroke)


_ONE_EYE = (("right", rule(r"(?<![A-Za-z])(?:OD|(?i:right|rt) eye|RE)(?![A-Za-z])|右眼")), ("left", rule(r"(?<![A-Za-z])(?:OS|(?i:left|lt) eye|LE)(?![A-Za-z])|左眼")), ("both", rule(r"(?<![A-Za-z])(?:OU|(?i:both eyes|bilateral))(?![A-Za-z])|[雙兩]眼|兩側")))
#: 視力、眼壓一定兩眼都量，不算提到那一眼
_MEASURED = rule(r"\b(?:VA|IOP|PT|BCVA|UCVA|VF|HVF|OCT)\b[^\n,，;；]*", re.I)
_LIDS = (("upper", rule(r"\b(?:upper (?:eye)?lid|UL)\b|上眼[瞼皮]", re.I)), ("lower", rule(r"\b(?:lower (?:eye)?lid|LL)\b|下眼[瞼皮]", re.I)))
_FINGERS = tuple((n, rule(rf"\b(?:{english})\b|{chinese}", re.I)) for n, english, chinese in ((1, "thumb", "[大拇]指|大拇指"), (2, "index(?: finger)?", "食指"), (3, "middle finger|long finger", "中指"), (4, "ring finger", "無名指"), (5, "little finger|small finger", "小指")))
_HANDS = (("1", rule(r"(?<![A-Za-z])(?:(?i:right|rt)|R)(?![A-Za-z])|右")), ("2", rule(r"(?<![A-Za-z])(?:(?i:left|lt)|L)(?![A-Za-z])|左")))


def _only(said: str, choices: tuple[tuple[object, re.Pattern[str]], ...]) -> object:
    """整份只提到其中一個時的那一個。"""
    seen = [name for name, pattern in choices if pattern.search(said)]
    return seen[0] if len(seen) == 1 else None


def _which_eye(visit: clinics.Visit, sides: Mapping[str, tuple[str, str]]) -> None:
    """「結膜下出血」＋徵候「OS temporal subconj. hemorrhage」。"""
    eyes = [one for one in visit.ticked() if one.code[0] == "H" and one.code < "H60"]
    if len(eyes) != 1 or (side := _only(_MEASURED.sub(" ", "\n".join(visit.lines)), _ONE_EYE)) not in ("right", "left"):
        return
    one = eyes[0]
    if one.code[:5] in ("H00.0", "H00.1", "H01.0") and one.code[-1] == "9":
        if (lid := _only("\n".join(visit.lines), _LIDS)) and (code := f"{one.code[:-1]}{(1 if lid == 'upper' else 2) + (3 if side == 'left' else 0)}") in visit.names:
            return visit.change(one, code)
    if both := sides.get(one.code):
        visit.change(one, both[side == "left"])


def _which_finger(visit: clinics.Visit) -> None:
    for one in [one for one in visit.ticked() if one.code == "M65.30"]:
        said = "\n".join(line for line in visit.lines if any(pattern.search(line) for _n, pattern in _FINGERS))
        near = "\n".join(line[max(m.start() - 8, 0):m.end()] for line in visit.lines for _n, pattern in _FINGERS for m in pattern.finditer(line))
        finger, hand = _only(said, _FINGERS), _only(near, _HANDS)
        if finger and hand:
            visit.change(one, f"M65.3{finger}{hand}")


def eyes(book: Book) -> dict[str, tuple[str, str]]:
    """眼科沒寫哪一眼的代碼 → （右眼, 左眼）。"""
    names = {book.english[n].lower(): code for n, code in enumerate(book.codes) if code[0] == "H" and code < "H60"}
    made = {}
    for name, code in names.items():
        if "unspecified eye" in name and "eyelid" not in name:
            right, left = (names.get(name.replace("unspecified eye", f"{side} eye"), "") for side in ("right", "left"))
            if right and left:
                made[code] = (right, left)
    return made


_QUADRANTS = (("1", rule(r"\bcentral\b|乳暈下", re.I)), ("2", rule(r"\bUIQ\b|upper[- ]inner|內上", re.I)), ("3", rule(r"\bLIQ\b|lower[- ]inner|內下", re.I)), ("4", rule(r"\bUOQ\b|upper[- ]outer|外上", re.I)), ("5", rule(r"\bLOQ\b|lower[- ]outer|外下", re.I)))
_INSULIN = rule(r"(?<!再考慮 )(?<!再考慮)(?<!考慮 )(?<!考慮)(?<!consider )\binsulin\b|胰島素|metformin", re.I)
_DIET = rule(r"\bdiet(?:ary)?\b|飲食(?:控制|調整|衛教)", re.I)


def _from_the_rest(visit: clinics.Visit) -> None:
    """乳癌在哪一個象限寫在病史；妊娠糖尿病只做飲食控制。"""
    said = "\n".join(visit.lines)
    for one in visit.ticked():
        if re.match(r"C50\.9[12][129]$", one.code) and (part := _only(said, _QUADRANTS)):
            visit.change(one, f"C50.{part}{one.code[5:]}")
        elif one.code == "O24.419" and _DIET.search("\n".join(visit.plan)) and not _INSULIN.search(said):
            visit.change(one, "O24.410")


_SMOKES = rule(r"(?:smok\w*|抽菸|吸菸|菸)[^\n;；]{0,16}?(?:\d+(?:\.\d+)?\s*(?:PPD|packs?|包|支)|[一半兩][天包])|\d\s*PPD\b", re.I)
_QUIT = rule(r"\b(?:quit|ex-?|former|stopped|ceased)\b[^\n,，;；]{0,12}(?:smok|PPD)|(?:smok\w*|PPD)[^\n;；]{0,24}\b(?:quit|stopped|ceased)\b|已?戒菸?(?:了|\s*\d|[^\n]{0,3}年)|菸[^\n,，]{0,6}已戒", re.I)
_HELP_QUIT = rule(r"smoking cessation|quit smoking|varenicline|champix|nicotine (?:patch|gum|replacement)|戒菸", re.I)


def _smoker(visit: clinics.Visit) -> None:
    """病史寫每天抽多少、這一次處置在戒菸：尼古丁依賴，紙菸。"""
    told = "\n".join((*visit.history, *visit.signs))
    if _HELP_QUIT.search("\n".join(visit.plan)) and (m := _SMOKES.search(told)) and not _QUIT.search(told) and not any(one.code[:4] == "F17." for one in visit.ticked()):
        _more(visit, "F17.210", None, m[0])


#: 中風後吞嚥困難：另外寫哪一期（TAB I69.391「Use additional code to identify the type of dysphagia」）
_PHASES = (("R13.12", rule(r"oro-?pharyngeal|口咽", re.I)), ("R13.13", rule(r"(?<!oro)(?<!oro-)pharyngeal phase|咽部?期", re.I)), ("R13.11", rule(r"\boral phase|口腔期", re.I)))


_ONE_EDEMA = rule(r"\b(?:C?DME|CSME|DMO|macular (?:o?edema))\s*[,，:：(（]?\s*(OD|OS|right eye|left eye)\b|\b(OD|OS)\b\s*[:：]?\s*(?:C?DME|CSME)\b", re.I)
_LAYERS = (("4", rule(r"necrosis of (?:the )?bone|bone necrosis", re.I)), ("3", rule(r"necrosis of (?:the )?muscle|muscle necrosis", re.I)), ("2", rule(r"\bfat layer|subcutaneous (?:fat|tissue) (?:is |was )?(?:exposed|visible)|皮下脂肪(?:層)?(?:暴露|外露)", re.I)), ("1", rule(r"limited to (?:the )?(?:breakdown of )?skin|partial thickness", re.I)))
_NOT_SO = rule(r"\b(?:no|not|without)\s[^\n,，;；]*", re.I)
_POSITIVE = rule(r"(?<![A-Za-z])(?:ER|HR)\s*(?:\(\s*\++\s*\)|\++|positive|pos\b)|荷爾蒙(?:受體)?陽性", re.I)
_BITTEN = rule(r"\b(?:bite|bites|bitten)\b|咬傷|咬到", re.I)


def _put_together(visit: clinics.Visit) -> None:
    """診斷和徵候各寫一半的：哪一眼有黃斑水腫、哪一面蛀到哪裡、食道靜脈瘤是不是肝硬化來的。"""
    plan, said, ticked = "\n".join(visit.plan), "\n".join(visit.lines), {one.code for one in visit.ticked()}
    if any(re.match(r"K70\.3|K74\.[3-6]|K76\.6", code) for code in ticked):                    # TAB I85.1「Secondary esophageal varices」：先寫肝硬化
        for one in [one for one in visit.ticked() if one.code in ("I85.00", "I85.01")]:
            visit.change(one, f"I85.1{one.code[-1]}")
    if (swollen := _ONE_EDEMA.search(plan)) and (both := next((one for one in visit.ticked() if re.match(r"E1[013]\.3[2-5]93$", one.code)), None)):       # 「NPDR ou, DME os」：兩眼不同，各一個代碼
        eye = "2" if re.match(r"OS|left", swollen[1] or swollen[2], re.I) else "1"
        visit.put_aside(lambda one: one.code[4:] == "311" or one.code == "H35.81")
        _more(visit, f"{both.code[:6]}9{3 - int(eye)}", both, both.text)
        visit.change(both, f"{both.code[:6]}1{eye}")
    elif eyes_of_dm := [one for one in visit.ticked() if re.match(r"E1[013]\.3[2-5]1[12]$", one.code)]:
        other = f"{eyes_of_dm[0].code[:6]}9{3 - int(eyes_of_dm[0].code[-1])}"
        visit.found = [one._replace(spare=False) if one.code == other and one.spare and not one.unsure else one for one in visit.found]
        if swollen and re.search(r"\bN?PDR\b[^\n,，;；]{0,12}\b(?:OU|both eyes)\b", plan, re.I) and not any(one.code == other for one in visit.ticked()):
            _more(visit, other, eyes_of_dm[0], eyes_of_dm[0].text)
    held = [one for one in visit.found if one.spare and not one.unsure and one.text and one.text in plan]
    for one in held:                                                                              # 診斷欄自己寫的，另一個併發症、分期不同就被放到旁邊
        if re.match(r"E1[013]\.4[02]", one.code) and any(re.match(r"E1[013]\.(?:62|5)", code) for code in ticked) and not any(code[4:5] == "4" for code in ticked if code[:2] == "E1") or re.match(r"E1[013]\.3[1-5]", one.code) and not any(code[:5] in (one.code[:5], "E11.3") for code in ticked) or re.match(r"C8[1-5]", one.code) and not any(code[:2] == "C8" for code in ticked):
            visit.found = [two._replace(spare=False) if two is one else two for two in visit.found]
    if "D35.2" in ticked and re.search(r"prolactinoma|泌乳激素瘤", said, re.I):                      # 第 2 章說明：有功能的腫瘤另加第 4 章的代碼
        _more(visit, "E22.1", None, "prolactinoma")
    if "E26.01" in ticked and re.search(r"adenoma|\bAPA\b|腺瘤", plan, re.I) and not any(code[:5] == "D35.0" for code in ticked):
        _more(visit, f"D35.0{_only(plan, _HANDS) or '0'}", None, "adrenal adenoma")
    if "E11.69" in ticked and re.search(r"\bED\b|erectile|勃起", plan, re.I):
        visit.put_aside(lambda one: one.code == "N52.9")
        _more(visit, "N52.1", None, "erectile dysfunction")
    if any(re.match(r"C50\.", code) for code in ticked) and _POSITIVE.search(plan):               # TAB C50「Use additional code to identify estrogen receptor status (Z17.0, Z17.1)」
        _more(visit, "Z17.0", None, "ER(+)")
    for one in [one for one in visit.ticked() if re.match(r"C8[1-5]\.\d0$", one.code)]:              # 第三期：橫膈上下都有，就是多處淋巴結；只看淋巴瘤那一句
        if re.search(r"stage\s*(?:III|3)|(?:both|above and below)[^\n]{0,12}diaphragm", visit.beside(one), re.I):
            visit.found = [two for two in visit.found if two is one or two.code[:5] != one.code[:5]]
            visit.change(one, f"{one.code[:-1]}8")
    for one in [one for one in visit.ticked() if re.match(r"S(?:01\.\d|[1-9]1\.\d)0", one.code)]:       # 「monkey bite, open wound R hand」
        if _BITTEN.search(visit.beside(one)):
            visit.change(one, f"{one.code[:5]}5{one.code[6:]}")
    teeth.settle(visit, _more)
    deep = [one for one in visit.ticked() if re.match(r"L97\.\d\d9$", one.code)]
    if len(deep) == 1 and (layer := next((digit for digit, words in _LAYERS if words.search(_NOT_SO.sub(" ", said))), "")):       # 「R plantar ulcer, fat layer」寫在徵候
        visit.change(deep[0], deep[0].code[:-1] + layer)
    if re.search(r"\bno (?:evidence of |sign of )?(?:local )?recurren|\bNED\b|(?:沒有|無|未)復發", plan, re.I):         # 切乾淨、沒有復發的：列兩種讓醫師選（使用者定案 2026-12-28）
        visit.put_aside(lambda one: bool(re.match(r"C4[34]", one.code)) and any(re.search(r"\bno (?:evidence of |sign of )?(?:local )?recurren|\bNED\b|(?:沒有|無|未)復發", line, re.I) and one.text in line for line in visit.plan))
    if bare := next((one for one in visit.found if one.code == "L03.90" and one.text in plan), None):                    # 「1. dog bite, right hand 2. secondary cellulitis」：感染的就是那個傷口
        spots = {(2 if one.code[1] in "456" else 4) + int(one.code[6]) for one in visit.ticked() if re.match(r"S(?:41\.[01]|51\.[08]|61\.[45]|71\.1|81\.[08]|91\.[03])\d[12]", one.code)}
        if len(spots) == 1:
            visit.change(bare, f"L03.11{spots.pop()}")
    if any(code[:5] == "M35.0" for code in ticked):                                               # 乾燥症的口乾
        visit.found = [one for one in visit.found if one.code != "R68.2"]
    if any(code[:4] == "A08." for code in ticked):                                                # 「norovirus AGE」：已經知道是哪一種
        visit.put_aside(lambda one: one.code == "A09")
    if "D69.0" in ticked:                                                                         # Nephritis, Schönlein-Henoch D69.0 [N08]
        for one in [one for one in visit.ticked() if one.code == "N05.9"]:
            visit.change(one, "N08")
    if any(re.match(r"C0|C1[0-4]|C3[0-2]", code) for code in ticked):                             # 口腔癌的病理報告：不是皮膚的
        visit.found = [one for one in visit.found if one.code[:3] != "C44" or one.text in visit.chosen or re.search("skin|皮膚", one.text, re.I)]


def settle(visit: clinics.Visit, sides: Mapping[str, tuple[str, str]], today: date) -> list[Finding]:
    """`visit.found` 調整過的樣子。`sides`：沒寫哪一側的代碼 → （右, 左）。"""
    _treatment(visit)
    _after_stroke(visit, today)
    _which_eye(visit, sides)
    _which_finger(visit)
    _from_the_rest(visit)
    _smoker(visit)
    _put_together(visit)
    if any(one.code[:3] == "I69" and one.code.endswith("91") for one in visit.ticked()) and (phase := next((code for code, said in _PHASES if said.search("\n".join(visit.plan))), "")) and not any(one.code[:4] == "R13." for one in visit.ticked()):
        _more(visit, phase, None, "dysphagia")
    if any(one.code[:3] == "L97" for one in visit.ticked()) and re.search(r"\bT?[12]?DM\b|diabet|糖尿病", "\n".join(visit.plan), re.I):       # 病史「DM foot」、診斷「type 2 DM with L foot ulcer」
        visit.found = [one._replace(spare=False) if one.code == "E11.621" and one.spare and not one.unsure else one for one in visit.found]
    codes = {one.code for one in visit.ticked()}
    if codes & {"E10.51", "E10.52", "E11.51", "E11.52"}:                 # 周邊血管病變已經寫在糖尿病的代碼裡
        if re.search(r"gangrene|壞疽", "\n".join(visit.plan), re.I):     # 「T2DM, PAOD with gangrene」
            for one in [one for one in visit.found if one.code in ("E10.52", "E11.52") and one.spare and not one.unsure]:
                visit.found = [two._replace(spare=False) if two is one else two for two in visit.found if two.code != f"{one.code[:-1]}1"]
        visit.put_aside(lambda one: one.code in ("I73.9", "I96"))
    if codes & {"J44.1", "J44.9"} and any(re.match(r"J1[2-8]|J2[0-2]", code) for code in codes) and "J44.0" not in codes:         # COPD 合併下呼吸道感染：J44.0，另外寫是哪一種感染
        old = next(one for one in visit.ticked() if one.code in ("J44.1", "J44.9"))
        if old.code == "J44.9":
            visit.change(old, "J44.0")
        else:
            _more(visit, "J44.0", old, old.text)
    return visit.found


CODES = (*(f"L03.11{n}" for n in "3456"), *(f"L97.{part}{side}{layer}" for part in "123458" for side in "012" for layer in "1234"), "E22.1", "D35.00", "D35.01", "D35.02", "N52.1", "I85.10", "I85.11", "Z17.0", *(f"C8{kind}8" for kind in ("1.0", "1.1", "1.2", "1.3", "1.4", "1.7", "1.9", "2.0", "2.1", "2.2", "2.3", "2.4", "2.5", "2.6", "2.8", "2.9", "3.0", "3.1", "3.3", "3.5", "3.7", "3.8", "3.9", "4.4", "4.6", "4.7", "4.9", "5.1", "5.2", "5.8", "5.9")),
         "N08", *teeth.CODES, *(f"E1{kind}.3{stage}{edema}{eye}" for kind in "013" for stage in "2345" for edema in "19" for eye in "12"), "R13.11", "R13.12", "R13.13", "F17.210", "O24.410", *(f"C50.{part}{sex}{side}" for part in "12345" for sex in "12" for side in "129"), "Z51.11", "Z51.12", "J44.0", *(f"I69.3{last}" for last in ("51", "52", "53", "54", "59", "91", "20", "21", "22", "92", "93")), *(f"M65.3{finger}{hand}" for finger in range(1, 6) for hand in "12"),
         *(f"H0{kind}{n}" for kind in ("0.01", "0.02", "0.03", "0.1", "1.00") for n in "1245"))
