"""開完刀回診、拆線、洗腎、治療結束的癌症：整份病歷讀完再調整（沒勾皮膚科時）。

官方規則：已經切掉的病不再編現在的代碼（編碼指引 IV.J），回診的理由是術後照護（Z47、Z48）、拿掉管子（Z46.6）。
外傷的術後用原來的代碼、第七碼 D，不用 Z47、Z48。
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from . import clinics, fractures
from .surgical import by_the_clock

if TYPE_CHECKING:
    from .notes import Finding

#: 這些手術做完，這些病就沒有了：（病, 手術）。官方索引沒有寫「術後仍編原病」的例外
_CURES = tuple((re.compile(code), re.compile(rf"(?<![A-Za-z])(?:{done})(?![A-Za-z])", re.I)) for code, done in (
    (r"K8[0-2]", r"(?:lap\w*\.?\s*|open\s*)?cholecystectomy|(?-i:LC|OC)|膽囊切除\w*|切膽"), (r"K3[5-8]", r"(?:lap\w*\.?\s*)?append(?:ec|icec)tomy|(?-i:LA)|闌尾切除\w*|盲腸(?:切除|手術|開刀)"),
    (r"K4[0-6]", r"hernio(?:rrhaphy|plasty)|hernia repair|(?:mesh )?repair|(?-i:TEP|TAPP|IPOM)|lichtenstein|疝氣(?:修補|手術|開刀)\w*"), (r"K6[04]|K61", r"hemorrhoid(?:ec|opex)\w*|(?-i:PPH)|fistul(?:ec|o)tomy|痔瘡(?:切除|手術|開刀)"),
    (r"M5[01]|M48\.0|M43\.1|M47\.[12]", r"(?:micro-?)?(?:disc|lamin|foramin|corpec)\w*(?:tomy|plasty)|(?-i:ACDF|TLIF|PLIF|OLIF|LLIF|XLIF|MISS)|fusion|decompression|椎間盤切除\w*|減壓\w*|融合\w*"),
    (r"M1[67]|M87", r"(?-i:TK[AR]|TH[AR]|UKA|BHA)|\w*arthroplasty|(?:knee|hip|joint) replacement|人工[膝髖]?關節\w*"), (r"M19\.0[123]", r"(?-i:TSA|RSA)|shoulder arthroplasty"),
    (r"J35|J03", r"tonsill\w*tomy|(?-i:T&A|T\+A)|adenoid\w*tomy|扁桃[腺體]切除\w*"), (r"J34\.[23]", r"septo\w*plasty|turbin\w*|(?-i:SMT|SMR)"), (r"H71|H66\.[1-3]", r"(?:tympano-?)?mastoid\w*tomy|tympanoplasty"),
    (r"D25|N80|D06|N8[1-7]|D27", r"(?:lap\w*\.?\s*)?(?:\w*hysterectomy|myomectomy|oophorectomy|cystectomy|conization)|(?-i:LAVH|LSH|LTH|ATH|TLH|VTH|LEEP|BSO)|子宮(?:切除|鏡手術)\w*|肌瘤切除\w*"),
    (r"E04|D34|E05", r"(?:total |hemi-?|sub-?total )?thyroid(?:ec|\s*lob)\w*|甲狀腺切除\w*"), (r"N20|N13\.2", r"stone[- ]free|無(?:殘留)?結石|no residual stone"), (r"G56\.0", r"(?-i:CTR)|(?:carpal tunnel|open) release|腕隧道(?:減壓|手術)"),
    (r"M65\.3", r"(?:A1 pulley |trigger finger |open )?release"), (r"H02\.4", r"blepharoplasty|levator (?:advancement|resection)|ptosis (?:repair|surgery)"), (r"I83", r"(?-i:EVLT|RFA|EVLA)|(?:vein )?stripping|靜脈曲張(?:手術|雷射)"),
    (r"D1[0-6]|D3[0-6]|N60|N63|D24|L72|Q18", r"excision|removal|resection|lumpectomy|parotidectomy|切除\w*")))
_OPERATED = re.compile(r"\bs/p\b|status post|\bpost-?\s?op\w*|\bpost\s+(?=[A-Z])|\bPOD\b|術後|開完刀|開刀後|手術後|\bafter\b", re.I)
_LEFT_OVER = re.compile(r"recur\w*|residual|persist\w*|remain\w*|relaps\w*|another|new\b|復發|殘留|殘餘|又(?:長|來)|(?:arrange|plan|schedule|await|admit|suggest|consider|refer|need)\w*\b[^;；。\n]{0,25}$", re.I)
_NONE_LEFT = re.compile(r"\b(?:no|without|free of)\s+(?:evidence of |local |any )*(?:recur\w*|residual\w*|relaps\w*)|無(?:局部)?(?:復發|殘留)", re.I)
_AHEAD = re.compile(r"(?:arrange|plan|schedule|await|admit|suggest|consider|refer|need|for|candidate)\w*\b[^;；。\n,，]{0,20}$|(?:安排|建議|考慮|準備|預計|排定)[^;；。\n,，]{0,10}$", re.I)

_STITCHES = re.compile(r"(?:remov\w*|take (?:out|off)|off|拆)\s*(?:of )?(?:the |all )?(?:stitch|suture|staple)\w*|(?:stitch|suture|staple)\w*\s*(?:removal|removed|off\b|out\b)|(?<![A-Za-z])R/S(?![A-Za-z])|拆線|拆釘", re.I)
_TUBE = re.compile(r"(?:remov\w*|拔除?|移除)\s*(?:of )?(?:the |Lt |Rt |left |right )*(?:D-?J|DBJ|double[- ]?J|ureteral)\b|\b(?:D-?J|DBJ|double[- ]?J|ureteral stent)\b[^;；。\n,，]{0,18}remov|拔\s*(?:D-?J|雙J)", re.I)
_DIALYSIS = re.compile(r"(?<![A-Za-z])(?:HD|H/D|CAPD|APD|CCPD|PD|hemodialysis|peritoneal dialysis|dialysis)(?![A-Za-z])|洗腎|透析", re.I)
_NOT_ON = re.compile(r"(?:not (?:yet )?on|refuse\w*|prepar\w*|plan\w*|discuss\w*|before|pre-?|尚未|未|還沒|不需|準備|拒絕|考慮|討論)\s*(?:for |to )?(?:[A-Za-z]+ )?$", re.I)
_JOINT_REPLACED = re.compile(r"Z96\.6")
_RECENT = re.compile(r"(?<!\d)(?:\d{1,2}\s*(?:d|days?|w|wks?|weeks?)\b|\d{1,2}\s*[天週周]|[1-3]\s*(?:m|mo|mos|months?)\b|[一二兩三]個?月|[一二三四五六七八]\s*[週周])|\bPOD\b|rehab|復健|ROM|stiff|(?:recovery|recovering)\b|wound|傷口", re.I)
_CHECKED = re.compile(r"\bPOD\b|post-?\s?op\w*|wound|傷口|術後|s/p", re.I)
#: 術後照護是哪一系統（Z48.81-）：看原來是什麼病
_SYSTEMS = (("Z48.815", re.compile(r"K")), ("Z48.816", re.compile(r"N")), ("Z48.811", re.compile(r"M4[78]|M5[01]|G")), ("Z47.89", re.compile(r"M")), ("Z48.810", re.compile(r"H")), ("Z48.813", re.compile(r"J")))
#: 失智沒說是什麼引起的（F03）；同一份病歷寫了阿茲海默、巴金森、路易氏體：官方規定改用 F02，跟在那個病後面
_CAUSES_DEMENTIA = re.compile(r"G30|G31\.[08]|G20|G10|B20")
_CRISIS = re.compile(r"\b(?:HTN|hypertensive|hypertension)\s*(?:urgency|emergency|crisis)\b|高血壓(?:急症|危象)", re.I)
_DEPTHS = (("1", re.compile(r"limited to (?:the )?(?:breakdown of )?(?:the )?skin|限於皮膚|表皮破損", re.I)), ("4", re.compile(r"necrosis of (?:the )?bone|bone necrosis|骨頭?壞死", re.I)), ("3", re.compile(r"necrosis of (?:the )?muscle|muscle necrosis|肌肉壞死", re.I)),
           ("2", re.compile(r"\bfat(?:ty)?(?: (?:layer|tissue))?(?: is| was)? (?:exposed|visible)|(?:exposed|visible) (?:subcutaneous )?fat|(?:to|into) (?:the )?(?:subcutaneous )?fat\b|(?:見|露出?|深及|到)脂肪", re.I)))
#: 小腿、足踝、足的靜脈潰瘍沒有靜脈曲張：官方索引 Ulcer, stasis → I87.2，潰瘍另用 L97
_STASIS = {"I83.0" + side + site: "L97" + place + side for side in "12" for site, place in (("1", ".1"), ("2", ".2"), ("3", ".3"), ("4", ".4"), ("5", ".5"), ("8", ".8"))}
_VARICOSE = re.compile(r"varic\w+|靜脈曲張|\bGSV\b|\bVV\b", re.I)
_NO_VARICOSE = re.compile(r"\b(?:no|without|denied|negative for)\b[^,，;；。\n]{0,20}varic\w+(?: veins?)?|[無沒][^,，;；。\n]{0,4}靜脈曲張", re.I)
CODES = (*(f"{code}{depth}" for code in _STASIS.values() for depth in "12349"), *(f"L97.{place}{side}{depth}" for place in "1234589" for side in "012" for depth in "12349"),
         *(f"I63.4{artery}{side}" for artery in "1234" for side in "1239"), *(f"F02.{how}{more}" for how in ("8", "A", "B", "C") for more in ("0", "11", "18", "2", "3", "4")), "O34.211", "O09.521", "O09.522", "O09.523", "O09.529",
         "Z48.02", "Z46.6", "H26.491", "H26.492", "H26.493", "K80.33", "B95.61", "B95.62", "L03.031", "L03.032", "L03.039", "R13.12", *(f"E{kind}.64{coma}" for kind in ("08", "09", "10", "11", "13") for coma in "19"), *(f"{lid}{side}" for lid in ("H01.00", "H01.01", "H01.02", "H02.88") for side in "AB"), "Z47.1", "Z99.2", "Z08", "I10", "Z98.890", *(code for code, _pattern in _SYSTEMS))


def _gone(one: Finding, visit: clinics.Visit) -> bool:
    """這個病已經開刀拿掉了：手術和病寫在同一句，或前面一欄寫了做過這個手術。"""
    done = next((done for code, done in _CURES if code.match(one.code)), None)
    if not done:
        return False
    line = visit.beside(one)
    if re.match(r"K3[5-8]|K8[0-2](?!\.[3-7])", one.code):         # 闌尾、膽囊拿掉就沒有了：手術可能寫在別的欄位
        line = next((each for each in (*visit.plan, *visit.history) if _OPERATED.search(each) and any(not _AHEAD.search(each[:m.start()]) for m in done.finditer(each))), line)
    if _LEFT_OVER.search(_NONE_LEFT.sub(" ", line)):
        return False
    if _NONE_LEFT.search(line) and _OPERATED.search(line):          # 「Lt cholesteatoma post-op, no residual」
        return True
    said = [m for m in done.finditer(line) if not _AHEAD.search(line[:m.start()])]
    return bool(said) and bool(_OPERATED.search(line) or _NONE_LEFT.search(line) or re.search(r"\d\s*(?:d|days?|w|wks?|weeks?|m|months?|years?|yrs?)\b[^;；。\n]{0,8}ago|20\d\d", line, re.I))


def _more(visit: clinics.Visit, code: str, like: Finding | None, text: str, spare: bool = False) -> None:
    """加一個代碼；已經列在旁邊的改成勾起來。"""
    if code in visit.names and code not in visit.have:
        old = next((one for one in visit.found if one.code == code), None)
        if old and (spare or not old.spare):
            return
        if old:
            visit.found.remove(old)
        visit.found.append((like or old or visit.blank)._replace(code=code, name=visit.names[code], text=text, spare=spare, unsure=False, skin=False, problem=0, doubt="", better=None, finer=None))


def _matched(pattern: re.Pattern[str], visit: clinics.Visit) -> str:
    return next((m[0].strip() for line in (*visit.plan, *visit.history) for m in pattern.finditer(fractures.STITCHES_LATER.sub(" ", line))), "")


def stasis(visit: clinics.Visit) -> list[Finding]:
    """「venous stasis ulcer, left ankle, due to CVI」沒有靜脈曲張：I87.2＋L97。"""
    said = "\n".join(visit.lines)
    for one in [one for one in visit.ticked() if one.code in _STASIS]:            # 只多寫了 stasis dermatitis 的，索引仍歸靜脈曲張
        if any(each.code == "I87.2" and (_NO_VARICOSE.search(said) or not re.search("dermatitis|eczema|皮膚炎|濕疹", each.text, re.I)) for each in visit.ticked()) and not _VARICOSE.search(_NO_VARICOSE.sub(" ", said)):
            visit.found = [each for each in visit.found if each is not one and each.code != f"{_STASIS[one.code]}9"]
            visit.found.append(one._replace(code=(code := f"{_STASIS[one.code]}9"), name=visit.names[code]))
    _same(visit)
    _depth(visit)
    return visit.found


def settle(visit: clinics.Visit) -> list[Finding]:
    """`visit.found` 調整過的樣子。"""
    before = visit.ticked()
    over = [one for one in before if _gone(one, visit)]
    visit.put_aside(lambda one: one in over)
    hurt = any(one.code[0] in "ST" for one in visit.ticked())
    if (said := _matched(_STITCHES, visit)) and not hurt:           # 外傷的拆線用外傷的代碼（第七碼 D）
        _more(visit, "Z48.02", None, said)
    if said := _matched(_TUBE, visit):
        _more(visit, "Z46.6", None, said)
    _joints(visit)
    _wounds(visit, over)
    _kidneys(visit)
    _minds(visit)
    _depth(visit)
    _with_it(visit)
    if any(re.match(r"Z4[678]", one.code) for one in visit.ticked() if one not in before):
        visit.put_aside(lambda one: one in before and not visit.decided(one) and not any(part.lower() in visit.planned.lower() for part in one.text.split("＋")))         # 「來拔 DJ, gout on febuxostat」
    return visit.found


def _joints(visit: clinics.Visit) -> None:
    for one in [one for one in visit.found if _JOINT_REPLACED.match(one.code) and not one.unsure]:
        line = visit.beside(one)
        if any(each.code[0] in "ST" for each in visit.ticked()) or not visit.decided(one):      # 骨折換的關節：用骨折的代碼
            continue
        if not any(re.match(r"T84|M(?!1[67]|25\.6)", each.code) for each in visit.ticked()):
            _more(visit, one.code, None, one.text)
            if _RECENT.search(line) or _RECENT.search("\n".join(visit.plan)):
                _more(visit, "Z47.1", None, one.text)


def _wounds(visit: clinics.Visit, over: list[Finding]) -> None:
    """只剩下術後回診：看原來是什麼病，用那一系統的術後照護。"""
    if not over or any(one.code[0] not in "Z" for one in visit.ticked()) or any(re.match(r"Z4[678]", one.code) for one in visit.ticked()):
        return
    one = over[0]
    if one.code[0] in "CD":
        return
    if code := next((code for code, pattern in _SYSTEMS if pattern.match(one.code)), ""):
        if _CHECKED.search(visit.beside(one)):
            _more(visit, code, None, one.text)


def _kidneys(visit: clinics.Visit) -> None:
    """末期腎病在洗腎：另加 Z99.2（官方 N18.6 底下寫明）。高血壓危象本身就說了有高血壓，和心衰竭、腎病合成一個代碼。"""
    kidney = next((one for one in visit.ticked() if one.code == "N18.6"), None)
    if kidney and any(not _NOT_ON.search(line[:m.start()]) for line in visit.lines if re.search(r"ESRD|HD|dialysis|洗腎|透析|CAPD|尿毒|uremi", line, re.I) for m in _DIALYSIS.finditer(line)):
        _more(visit, "Z99.2", None, "dialysis")
    codes = {one.code for one in visit.ticked()} | visit.have
    if any(code[:3] == "I16" for code in codes) and not any(re.match(r"I1[0-3]", code) for code in codes):
        heart, late = any(code[:3] == "I50" for code in codes), bool({"N18.5", "N18.6"} & codes)
        kidneys = any(code[:3] == "N18" for code in codes)
        code = ("I13.2" if late else "I13.0") if heart and kidneys else "I11.0" if heart else ("I12.0" if late else "I12.9") if kidneys else "I10"
        _more(visit, code, None, _matched(_CRISIS, visit) or "HTN")


#: 左邊那個寫了，右邊那個說的是同一件事（官方條目自己就包含）
_SAME_THING = ((r"M10|M1A", r"E79\.0$"), (r"M35\.0", r"H04\.12|K11\.7$|R68\.2$"), (r"M33", r"G72\.9$|M60\.9$"), (r"I83\.[012]", r"I83\.9"), (r"M15\.[12]$", r"M19\.04|M19\.90$"), (r"C34", r"R91\.[18]$"), (r"I69\.[0-389]2[0-2]", r"R47\."), (r"I69\.[0-389]91", r"R13\.10$"), (r"M35\.2$", r"K12\.[01]|N48\.5$|N76\.6$"), (r"H02\.83", r"L98\.7$"), (r"F0[123]|F1\d\.[129]5|F2[0-5]|F3[0-3]", r"F29$"), (r"F84|F8[028]", r"R62\.5"),
               *((rf"E{kind}\.(?:[2-5]|6[1-3])", rf"E{kind}\.9$") for kind in ("08", "09", "10", "11", "13")))


def _same(visit: clinics.Visit) -> None:
    if {"E10.9"} == {one.code for one in visit.ticked() if re.match(r"E(?:08|09|1[013])\.9", one.code)}:                    # 「T1DM」＋「diabetic nephropathy」：這個併發症是第一型的
        for one in [one for one in visit.ticked() if re.match(r"E11\.[2-6]", one.code) and not re.search(r"2", one.text)]:
            visit.change(one, f"E10{one.code[3:]}")
    codes = {one.code for one in visit.ticked()}
    drop = {code for code in codes for shown, hidden in _SAME_THING if re.match(hidden, code) and any(one != code and re.match(shown, one) for one in codes)}
    visit.found = [one for one in visit.found if one.code not in drop]
    if (nail := next((one for one in visit.ticked() if one.code == "L60.0"), None)) and (sore := next((one for one in visit.ticked() if one.code == "L03.019"), None)):        # 「ingrown toenail 2) paronychia」：同一隻腳趾
        line = visit.beside(nail)
        right, left = (bool(re.search(each, line, re.I)) for each in (r"\b(?:right|rt|R)\b|右", r"\b(?:left|lt|L)\b|左"))
        visit.change(sore, f"L03.03{9 if right == left else 1 if right else 2}")


def _with_it(visit: clinics.Visit) -> None:
    """官方寫明要一起編、或不能一起編的。"""
    codes = {one.code for one in visit.ticked()}
    if any(code[:3] == "I69" and code.endswith("91") for code in codes):                # I69.391：另加吞嚥困難是哪一期
        for one in [one for one in visit.found if one.code[:4] == "R13."]:
            if one.code == "R13.10" and re.search(r"oro-?pharyngeal|口咽", "\n".join(visit.plan), re.I):
                visit.change(one, "R13.12")
            elif one.spare:
                _more(visit, one.code, one, one.text)
    _same(visit)
    codes = {one.code for one in visit.ticked()}
    for one in [one for one in visit.ticked() if one.code in ("N63.10", "N63.20")]:                                     # 位置寫在徵候欄
        side = int(one.code[4])
        spots = {n for line in visit.signs if re.search((r"\bL(?:t|eft)?\b|左", r"\bR(?:t|ight)?\b|右")[side - 1], line, re.I) is None for n in by_the_clock(line, side)}
        if len(spots) == 1:
            visit.change(one, f"N63.{side}{spots.pop()}")
    if "D63.1" in codes:                                        # 腎病貧血：官方規定同時編慢性腎臟病
        for one in [one for one in visit.found if one.spare and one.code[:3] == "N18"][:1]:
            _more(visit, one.code, one, one.text)
    if "U09.9" in codes:                                        # 官方：先寫是什麼症狀，再加 U09.9
        visit.put_aside(lambda one: one.code == "U07.1")
        for one in [one for one in visit.found if one.spare and one.code[:4] == "R05." and any("COVID" in line and re.search("cough|咳", line, re.I) for line in visit.plan)][:1]:
            _more(visit, one.code, one, one.text)
    if low := next((one for one in visit.ticked() if one.code in ("E16.2", "E16.0", "E16.1")), None):                      # 索引：Diabetes, with, hypoglycemia
        if kind := next((code[:3] for code in sorted(codes) if re.match(r"E(?:08|09|10|11|13)\.", code)), ""):
            coma = re.search(r"\bcoma|unconscious|昏迷", visit.beside(low), re.I) and not re.search(r"\b(?:no|without|w/o)\s+(?:\w+\s+)?coma|[無沒]昏迷", visit.beside(low), re.I)
            visit.change(low, f"{kind}.64{'1' if coma else '9'}")
            visit.found = [one for one in visit.found if one.code != f"{kind}.9"]
    if (staph := next((one for one in visit.ticked() if one.code in ("A49.01", "A49.02")), None)) and any(re.match(r"M86|M00|L0[0-8]|N10|N39\.0|T81\.4|T84\.5|I33|M46|M72\.6|E1[013]\.6[29]", code) for code in codes):
        visit.change(staph, "B95.61" if staph.code[-1] == "1" else "B95.62")      # A49 的說明：已經知道感染在哪裡就用 B95
    for one in [one for one in visit.ticked() if one.code == "K80.32" and re.search(r"with (?:\w+ )?obstruct|obstructive jaundice|阻塞", visit.beside(one), re.I)]:
        visit.change(one, "K80.33")
    for one in [one for one in visit.ticked() if one.code in ("H26.40", "H26.49")]:
        line = visit.beside(one)
        right, left = (re.search(each, line, re.I) for each in (r"\b(?:OD|OU|right|both|bil\w*)\b|右|雙", r"\b(?:OS|OU|left|both|bil\w*)\b|左|雙"))
        if right or left:
            visit.change(one, f"H26.49{3 if right and left else 1 if right else 2}")
    for one in [one for one in visit.ticked() if re.match(r"H0(?:1\.0[0-2]|2\.88)[14]$", one.code)]:                       # 上下眼皮都有：A 右、B 左
        below = f"{one.code[:-1]}{int(one.code[-1]) + 1}"
        if below in {each.code for each in visit.ticked()}:
            visit.change(one, f"{one.code[:-1]}{'A' if one.code[-1] == '1' else 'B'}")
            visit.found = [each for each in visit.found if each.code != below]
    if codes & {"E26.01", "E26.09"} and re.search("adenoma|腺瘤", visit.planned, re.I):   # 皮質醛酮腺瘤：另加腎上腺良性腫瘤
        for one in [one for one in visit.found if one.spare and one.code[:5] == "D35.0"]:
            _more(visit, one.code, one, one.text)
    if codes & {"Z01.411", "Z01.419"}:                          # Z12.4 Excludes1：婦科檢查順便抹片
        visit.found = [one for one in visit.found if one.code != "Z12.4"]
    if any(re.match(r"J91\.0|C7[78]|C79\.[0-8]", code) for code in codes):               # 「metastatic」已經寫了轉移到哪裡
        visit.found = [one for one in visit.found if one.code != "C79.9"]
    if any(re.match(r"T15\.[0-8]", code) for code in codes):
        visit.found = [one for one in visit.found if one.code[:5] != "T15.9"]
    for one in [one for one in visit.ticked() if re.match(r"F1\d\.95", one.code)]:         # 「甲基安非他命引起的精神病；amphetamine dependence」：依賴併在同一碼
        if used := next((code for code in codes if code[:3] == one.code[:3] and re.match(r"F1\d\.[12]", code)), ""):
            visit.change(one, f"{used[:5]}{one.code[5:]}")
            visit.found = [each for each in visit.found if each.code != used]
    if "I70.21" in {code[:6] for code in codes}:
        visit.found = [one for one in visit.found if one.code != "I73.9"]
    for one in [one for one in visit.ticked() if one.code[:4] == "I63." and one.code[4] == "5" and one.code[5:6] in tuple("1234")]:
        if re.search(r"cardio-?embol|\bembol", visit.beside(one) + "\n" + "\n".join(visit.plan), re.I) and not re.search(r"\b(?:no|r/o)\b[^,，;；\n]{0,15}embol|athero-?embol", visit.planned, re.I):
            visit.change(one, f"I63.4{one.code[5:]}")


def _minds(visit: clinics.Visit) -> None:
    if any(_CAUSES_DEMENTIA.match(one.code) for one in visit.ticked()):
        for one in [one for one in visit.found if one.code[:3] == "F03" and not one.unsure]:
            visit.change(one, f"F02.{one.code[4].replace('9', '8')}{one.code[5:]}")          # 沒寫輕重：F03 是 9，F02 是 8
        if any(re.match(r"F02\.(?!80)", one.code) for one in visit.ticked()):                    # 行為、輕重寫得更清楚的那一個就夠了
            visit.found = [one for one in visit.found if one.code != "F02.80"]


def _depth(visit: clinics.Visit) -> None:
    """腿、足的潰瘍只有一處，診斷同一句寫了多深。"""
    ulcers = [one for one in visit.ticked() if one.code[:3] == "L97" and one.code[-1] == "9"]
    if not ulcers and (vein := next((one for one in visit.ticked() if one.code in _STASIS), None)):          # I83.0- 的說明：另加 L97 寫潰瘍多深；有寫才加
        ulcers = [vein._replace(code=f"{_STASIS[vein.code]}9")]
    if len(ulcers) == 1:
        one = ulcers[0]
        for lines in (visit.plan, visit.signs):
            depths = {depth for line in lines for depth, pattern in _DEPTHS if pattern.search(line) and not re.search(r"\bno\b[^,，;；]{0,20}$|無", line[:pattern.search(line).start()], re.I)}      # type: ignore[union-attr]
            if len(depths) == 1 and one not in visit.found:
                return _more(visit, f"{one.code[:-1]}{depths.pop()}", one, one.text)
            if len(depths) == 1:
                visit.change(one, f"{one.code[:-1]}{depths.pop()}")
                return
