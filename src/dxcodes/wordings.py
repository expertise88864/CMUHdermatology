"""病歷常見、但規則不認得的寫法，先換成規則認得的那一種：沒有、懷疑、家人、陰性、編號、錯字、簡體字。

`same_way.settled` 最先做的就是這裡。只換寫法，不判斷是什麼病；很短、可能是別的意思的字（像、似、父、RO），
後面緊接著病名（`known`）才換。2026-12-29 用 670 組句型試過之後補的。
"""
from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Any

from . import levels
from .quick import rule

Known = Callable[[str], Sequence[tuple[int, int, Any]]]
_START = r"(?:^|(?<=[\n,，;；、。:：(（\s]))"
_STOP = r"(?=\s*(?:$|[\n,，;；。、/)）]))"
_MINUS = r"[(（\[]\s*[-−–]\s*[)）\]]"

# ── 簡體字、同音錯字 ──
_SIMPLIFIED = str.maketrans("湿荨带状疮银肤头发压肿胀脏肾胆肠损伤过药疗诊断脉颈脑经关节风类红质溃疡痒癣痈疖脓单纯鸡脚气龙视网龈龋齿窦听聋鸣贫结动忧郁虑癫痫瘫痪痹妇产宫术缩异应变坏湿疱阴阳",
                            "濕蕁帶狀瘡銀膚頭發壓腫脹臟腎膽腸損傷過藥療診斷脈頸腦經關節風類紅質潰瘍癢癬癰癤膿單純雞腳氣龍視網齦齲齒竇聽聾鳴貧結動憂鬱慮癲癇癱瘓痺婦產宮術縮異應變壞濕疱陰陽")
_IS_SIMPLIFIED = rule("[湿荨带疮银肤头发压肿胀脏肾胆肠损伤过药疗诊断脉颈脑经关节风类红质溃疡癣痈疖脓单纯鸡脚气龙视网龈龋齿窦听聋鸣贫结动忧虑癫痫瘫痪妇产宫术缩异应变坏阴阳]")
_RASH = rule(r"(?<=[濕溼])診(?![間所斷療治察])|(?<=蕁[麻蔴痳痲])診|(?<=帶狀[疱泡皰孢])診|(?<=汗[疱泡皰])診|(?<=玫瑰糠)診")
_WRONG = tuple((rule(pattern), new) for pattern, new in (
    (r"蕁[蔴痳痲](?=疹)", "蕁麻"), (r"(?<=[狀純])孢(?=疹)", "疱"), (r"縟瘡", "褥瘡"), (r"(?<=[蕁癢])痲疹", "麻疹")))

#: 同一個字的不同寫法：這樣寫已經認得時不動
_SAME_CHARACTERS = (("瘢痕", "疤痕"), ("皮炎", "皮膚炎"), ("虱", "蝨"), ("粃糠疹", "糠疹"), ("瘙癢", "搔癢"), ("沈", "沉"))
#: 「腳底長疣」「臉上長痣」
_GROWS = rule(r"(?<=[一-鿿])(?:又|都)?長(?:了|出)?(?:一[顆個粒]|很多|好多)?(?=疣|疔|痣|雞眼|粉刺|青春痘|帶狀)")
#: 「dermatitis, contact」：病名在前、哪一種在後
_TURNED = rule(r"\b(syphilis(?=\s*,\s*(?:early|late|latent|primary|secondary))|dermatitis|urticaria|alopecia|lichen planus|acne|rosacea|hyperhidrosis)\s*,\s*((?:early |late )?latent|primary|secondary|contact|perioral|periorbital|cholinergic|factitious|solar|idiopathic|scarring|cicatricial|androgenetic|androgenic"
                     r"|hypertrophic|erosive|neonatal|palmoplantar|axillary|papulopustular|phymatous)" + _STOP, re.I)

#: 「SCARs」是嚴重藥物不良反應，不是疤痕；大小寫要一樣
_DRUG_ERUPTION = rule(r"\bSCARs\b(?=\s*(?:[,，(（]|$|due\b|to\b|related\b))", re.M)
_LUNG_OVERLAP = rule(r"\boverlap syndrome\s+(?:of|between|with)\s+(?=OSA|COPD|asthma)", re.I)

# ── 編號、型別、縮寫 ──
_CIRCLED = rule(r"[^\S\n]*([①-⑳])[^\S\n]*")
_ROMAN = rule(r"(?<=[A-Za-z一-鿿])\s?([ⅠⅡⅢⅣⅤ])")
_GLUED_ITEM = rule(r"(?<=[一-鿿])(\d{1,2})[.、)](?=[A-Za-z一-鿿])")
_LIMB = rule(r"(?<![\w/])([RL])([UL])E(?![\w/])")
_ORGAN_CA = rule(r"(乳房?|肺腺?|大腸|直腸|結腸|攝護腺|前列腺|肝|口腔|舌|鼻咽|子宮頸|子宮內膜|胃|食道|甲狀腺|膀胱|胰臟?|卵巢|皮膚|膽管|喉|下咽)\s?[Cc][Aa]\b(?!\s*[-:=]?\s*[\d(]|\s*(?:偏|正常|低|高|值|濃度|指數|補充))")
_TRANSPLANT = rule(r"(?<=[a-z]\s)(?:Tx|TX|Tpl|TPL|Txp)\b")
_GRAFTED = rule(r"\b(?:liver|kidney|renal|heart|lung|corneal?|BM|bone marrow|PBSC|stem cell)\s$", re.I)
_DM_TYPE = rule(r"(?<!第)(?<![\d一二])([一二12])型(?=糖尿病)")

# ── 沒有 ──
_NONE = tuple((rule(pattern, flags), new) for pattern, new, flags in (
    (r"\bCKD(?=[1-5][ab]?\b)", "CKD ", 0),
    (r"[ΘøØ⊖](?=[^\S\n]*[A-Za-z一-鿿]{2})", "no ", 0),
    (r"(?<=\S)\s*\[\s*([-+])\s*\]", r" (\1)", 0),
    (rf"(?<=[A-Za-z一-鿿])\s*[:：]\s*N{_STOP}|(?<=[一-鿿])N{_STOP}", " (-)", 0),
    (rf"{_START}nil(?=[^\S\n]+[A-Za-z]{{2}})", "no", re.I),
    (r"\b(?:has|have) been excluded\b", "excluded", re.I), (r"\bcontact (?:history|hx) of\b", "contact with", re.I),
    (r"\bPSA(?![A-Za-z])\s*(?:偏高|升高|過高|高|high\b|elevated\b|↑)", "elevated PSA", 0), (r"\bSBP(?=\s*(?:[:：=<>≥≤~]?\s*\d|偏?[高低]|升高|正常|high\b|low\b|around\b|goal\b|target\b))", "BP", 0), (r"\bAPS(?=\s*score\b)", "pain", re.I),
    (r"\b(?<!acquired )(?<!congenital )absence of\b|\b(?:does|do|did)(?: not|n['’]t) have\b|\bnever had\b", "no", re.I),
    (r"(?:從來?|並)?未有過?|不曾(?:有|得)?過?|從未(?:有|得)過?|[沒未]得過", "沒有", 0),
    (r"(?:不太|不大|不怎麼)像|(?:暫時?|目前)?不(?:予)?考慮(?=[A-Za-z一-鿿])", "不像", 0),
    (r"的?(?:可能性?|機率|機會)(?:較|很|偏|非常)?(?:低|不高|不大|小)|不太可能(?=\s*(?:$|[\n,，;；。]))", " unlikely", 0),
))
#: 「DM no」「HTN - denied」「藥物過敏 沒有」自己一行：答的是前面那一項，不是下一行
_ANSWERED = rule(r"(?m:^)(?P<it>[^\n,，;；:：]{2,40}?)(?:[^\S\n]*[-–=][^\S\n]*|[^\S\n]+)(?:no|nil|denied|否認|沒有|無)[^\S\n]*(?=\n|\Z)", re.I)
#: 「psoriasis and urticaria denied」說的是兩個，留著原來的字讓後面一起看
_SEVERAL = rule(r"\b(?:and|or)\b.*(?:denied|否認)", re.I)
_ASKED_ABOUT = rule(r"(?:(?:known|any|other|recent|major|food|drug|medication|medicine|family|past|medical|personal|travel|contact|surgical|operation)\s+)*(?:allerg(?:y|ies)|fever|smoking|alcohol|surgery|trauma|pregnan(?:cy|t)|travel|history|hx|FHx?|PHx?)"
                    r"|(?!有)[一-鿿]{0,4}(?:過敏史?|發燒|家族史|病史|旅遊史|接觸史|手術史|抽菸|喝酒|懷孕|外傷)", re.I)
_NUMBERED = rule(r"\s*(?:\d{1,2}[.)]|[-*•])?\s*")
#: 「DM: no HTN: no psoriasis: yes」寫在同一行
_NEXT_ASKED = rule(r"(?P<was>[^\n,，;；:：]{2,40})([:：][^\S\n]*(?:no|nil|yes|denied|無|有))[^\S\n]+(?=(?P<it>[^\n,，;；:：]{2,25}?)[^\S\n]*[:：])", re.I)
_BOX, _CHECKED = "[□☐◻]", "[■☑☒✓✔▣]"
#: 用括號打的方框：「[ ] eczema [v] psoriasis」。只有空的、或只有打勾的，不算
_TYPED_EMPTY, _TYPED_FULL = rule(r"\[[ _]?\]|[(（] ?[)）]"), rule(r"\[[vVxX]\]|[(（][vV][)）]")
#: 檢驗的膽紅素，不是兩側
BILIRUBIN = rule(r"\b(?:total|direct|indirect|[TD])[ ./-]?\s?bil\b\.?|\bbil\b\.?(?=\s*(?:[(（][TD/]+[)）])?\s*[:：=]?\s*\d+(?:\.\d|\s*(?:mg|/)))", re.I)
_YES_NO = ((rule(rf"\s*{_BOX}\s*有\s*{_CHECKED}\s*(?:無|沒有|否)|\s*{_CHECKED}\s*(?:無|沒有|否)\s*{_BOX}\s*有"), " (-)"),
           (rule(rf"\s*{_CHECKED}\s*有\s*{_BOX}\s*(?:無|沒有|否)|\s*{_BOX}\s*(?:無|沒有|否)\s*{_CHECKED}\s*有"), " (+)"))
_SIGNED = rule(r"(?<![^\s,，/])([+\-−])([A-Za-z]{2,}|[一-鿿]{2,8})")
#: 檢查做了是陰性：不是有這個病。刮片陰性不能說沒有，問醫師
_TESTED = rule(r"(?<=[一-鿿A-Za-z])\s*(?:病毒|抗原|抗體|核酸|血清|PCR|NS1)*(?:快篩|篩檢|檢測|檢驗|檢查|試驗|吹氣|培養|血清|NS1|PCR)(?:結果|檢查|試驗|測試)*\s*[:：]?\s*(?:均|皆|都|為|呈)?\s*(?:陰性|neg(?:ative)?\b|" + _MINUS + ")", re.I)
_TESTED_EN = rule(r"(?<=[A-Za-z])(?:\s+(?:A/B|A&B|A\+B))?(?:\s+(?:rapid|antigen|Ag|NS1|PCR|RT-PCR|breath|tests?|testing|screen(?:ing)?|serology)){1,4}\s*[:：]?\s*(?:(?:was|is|were|are|all|both)\s+)*(?:neg(?:ative)?\b|" + _MINUS + ")", re.I)
_SCRAPED = rule(r"(?<=[一-鿿])(?:皮膚)?(?:刮片|鏡檢)(?:檢查|結果)*\s*[:：]?\s*(?:陰性|" + _MINUS + ")")
#: 檢驗、地方的名字裡有病名
_NAMES = tuple((rule(pattern), new) for pattern, new in ((r"\s*[(（]麻疹[型樣狀]?[)）]|(?<![一-鿿])麻疹[型樣狀](?=藥物?疹|疹)", ""), (r"重疊症候群\s*(?=[(（]?\s*(?:OSA|COPD|ACO))", ""), (r"胎兒生長(?:發育)?遲緩", "胎兒生長遲滯"), (r"類風[濕溼]性?因子", "因子檢驗"), (r"(?:洗腎|透析)(?=室|中心|護理)", "護理"), (r"(?<=[曾已])經(?=痛)", "有")))

#: 「(-) psoriasis」的減號說的是後面那個病，「scabies (-) eczema」說的是前面那個
_SIGN = rule(r"[(（\[]\s*(?P<sign>[-−–+])\s*[)）\]]")
_PART_ENDS = ",，;；、。:：(（"
_NAME_FOLLOWS = rule(r"[^\S\n]*(?=[A-Za-z一-鿿]{2})")
#: 病名後面才說要排除：「BCC: r/o」「scabies r/o; eczema」。下一行是編號的，問的是那一串
_ASKED_LAST = rule(r"(?P<it>[^\n,，;；:：。()（）]{2,40}?)(?:[^\S\n]*[:：][^\S\n]*|[^\S\n]+)(?:r\s*/\s*o|rule[- ]?out)[^\S\n]*(?=[,，;；]|[.。]?[^\S\n]*(?:\n(?!\s*[(（]?1[.)）、])|\Z))", re.I)
#: 自己一行的標題，說的是下面每一行：家族史、鑑別診斷、否認
_TITLE = rule(r"\s*(?:\d{1,2}[.)]\s*)?(?:(?P<kin>family\s*(?:history|hx|h/o)|FHx?|F/Hx?|家族(?:病)?史)\s*[:：]?"
              r"|(?P<ask>DDx?|D/Dx?|differential(?:\s+diagnos[ie]s)?|鑑別(?:診斷)?|r\s*/\s*o|rule[- ]?out|待排除)\s*[:：]?"
              r"|(?P<no>denied|denies|否認)\s*[:：])\s*", re.I)
_TITLE_ENDS = rule(r"\s*[-*•]?\s*(?:[(\[]?\d{1,4}\s*[/.年月\-]\s*\d{1,2}|(?:no|nil|none|denied|negative|unremarkable|non-?contributory|無|沒有|否認)\s*[.。]?\s*$|[(（]\s*[-−–]\s*[)）]\s*$)", re.I)
_BEFORE_COLON = rule(r"\s*(?:\d{1,2}[.)]\s*)?(?P<it>[^\n:：,，;；]{1,40}?)\s*[:：]")

# ── 懷疑、家人、以前（後面要緊接著病名）──
_ASK_EN = rule(r"(?<![\w/])(?:RO|s/o|S/O|(?i:considering|TBC|w/u(?: for)?|work-?\s?up for|concern(?:ing|s)? for|c/f|prevention of|(?:a?wait(?:ing)?|pending) (?:biopsy|pathology|report) for))\s+(?=[A-Za-z])")
_SHORT_ASK = rule(r"\b(prob|poss)\.\s*(?=[A-Za-z])", re.I)
_ASK = rule(r"(?:待查|不除外|不能[排除]除|(?<![不好太很大麼])(?:看起來|看來|有點|有些|好|很)?像是?|(?<![疑類近相不])似乎?是?|類似|應該?是|恐怕?[是為]?|(?:病人|患者)?自[認覺](?:有|是|為)?|是否[有為是]?|是不是|臨界性?)(?=[A-Za-z一-鿿])")
_ASK_BEHIND = rule(r"(?<=[一-鿿A-Za-z])\s*(?:(?:不能|無法|不)(?:完全)?除外|嗎\s*[?？]?)" + _STOP)
_SCREEN = rule(r"篩檢(?=[A-Za-z一-鿿])")
_KIN = rule(_START + r"(?:[父母弟妹兄姊姐夫妻]|老公|老婆|(?:家[裡中]|家族(?!性))(?:有人|中有人)?)(?:親)?(?:有|患|得)?(?=[A-Za-z一-鿿]{2})")
_KIN_EN = rule(r"\b(?:paternal|maternal)\s+(?=[A-Za-z])", re.I)
_KIN_BEHIND = rule(r"(?m:^)(?P<head>\s*(?:[^\n:：]{1,12}[:：]\s*)?(?:[^\n]*[,，;；]\s*)?)(?P<it>[^\n,，;；:：]{2,40}?)\s*(?:[:：]\s*(?:father|mother|brother|sister|parents?|son|daughter|father and mother|父親?|母親?|父母|兄弟|姊妹)|(?:\+ve |positive )?in (?:the )?family)" + _STOP, re.I)
_ONCE = rule(r"(?:(?<![A-Za-z])(?i:resolved|childhood(?!\s+(?:glaucoma|dermatomyositis|obesity|leuk))|ex-)\s*(?=[A-Za-z])|(?:小時候|幼時|兒時|年輕時|童年時?)(?:曾)?(?:有過?|得過)?(?=[A-Za-z一-鿿]))")
_GONE = rule(r"(?<=[一-鿿])(?:已(?:經)?(?:緩解|消退|關閉|戒[掉除]?)|消退|康復|(?:都)?(?:沒有?|未)再(?:復?發作?|犯)|(?<![痊未])癒)" + _STOP)
#: 前面寫了「未」「沒有完全」「逐漸」的還在
_NOT_YET = rule(r"(?:[未沒不難]|沒有|無法?|尚|部[分份]|逐?漸漸?|慢慢|開始|有點|稍微?|快要?)(?:能|見|完?全|明顯|太|再|得?以)*$")
#: 還沒做、不想做的：「拒絕血液透析」「討論胃造口」
_NOT_DONE = rule(r"(?:尚未|還沒|拒絕|不想|不願|討論|評估|考慮|建議|轉介|預約)(?:做|接受|開始|要)?(?=[A-Za-z一-鿿])")
#: 前幾胎的事：「前胎胎兒無心跳」「previous missed AB」
_LAST_TIME = rule(r"(?:(?<!未)曾經?有?|前一?胎|前次|上一?胎|\b(?:prior|previous(?:ly)?|(?:hx|history) of|h/o)\s+)(?=[A-Za-z一-鿿])", re.I)
_KIN_HAS = rule(r"\b(mother|father|wife|husband|sons?|daughters?|brothers?|sisters?|parents?)\s+(?:is|was|has|had|with)\s+(?:an?\s+)?(?=[A-Za-z])", re.I)
_FIRST = rule(r"\s+(?:initially|at first)\s*,?\s*(?=now\b)", re.I)
_NOT_BUT = rule(r"不是([^,，;；。\n是]{2,12})(?<!還)是(?=[A-Za-z一-鿿])")
#: 「BCC > SK」「eczema >> psoriasis」：比較像前面那個，還是兩個都要問
_LIKELIER = rule(r"(?<=[A-Za-z一-鿿)）])\s*(?:[>＞]{1,3}|[<＜]{1,3}|[≧≥≦≤])\s*(?=[A-Za-z一-鿿])")
_A_BIT_HIGH = rule(r"血壓(?=(?:有點|有些|稍微?|略|較|又)?高(?:了?一?點|一些|了些)|(?:有點|稍微?|略)高)")


def _next(known: Known, text: str, at: int) -> int:
    """這個位置開始的病名到哪裡；不是病名是 0。"""
    return max((end for start, end, _entry in known(re.split(r"[\n,，;；。]", text[at:at + 40])[0]) if start == 0), default=0)


def _before(pattern: re.Pattern[str], new: str, text: str, known: Known) -> str:
    return pattern.sub(lambda m: new if _next(known, m.string, m.end()) else m[0], text)


def _same_characters(text: str, known: Known) -> str:
    for old, new in _SAME_CHARACTERS:
        if old in text:
            text = "\n".join(line if old not in line or any(old in line[start:end] for start, end, _entry in known(line)) else line.replace(old, new) for line in text.split("\n"))
    return text


def _coded(known: Known, text: str, at: int, letters: str) -> bool:
    """這個位置開始的是不是病名，而且代碼是這幾個字母開頭的。"""
    return any(start == 0 and entry.code[0] in letters for start, _end, entry in known(re.split(r"[\n,，;；。]", text[at:at + 40])[0]))


def _is_known(known: Known, said: str) -> bool:
    """這幾個字最後是不是一個病名。"""
    said = said.rstrip()
    return any(end == len(said) for _start, end, _entry in known(said))


def _signs_in_front(line: str, known: Known) -> str:
    """寫在病名前面的「(-)」換成 no；寫在後面的不動。一行連著寫好幾個時（「(-) DM (-) HTN (+) eczema」）一項一項分開。"""
    signs = list(_SIGN.finditer(line))
    brackets = {m.start() for m in signs}
    out, at, in_front = [], 0, False
    for m in signs:
        begins = next((i + 1 for i in range(m.start() - 1, -1, -1) if line[i] in _PART_ENDS and i not in brackets), 0)
        first = not line[_NUMBERED.match(line, begins).end():m.start()].strip()               # type: ignore[union-attr]
        if first and line[begins - 1:begins] in (":", "：") and _is_known(known, re.split(r"[\n,，;；。]", line[:begins - 1])[-1]):      # 「HTN: (-) DM: (-)」
            first = False
        in_front = first or in_front and begins <= at
        follows = _NAME_FOLLOWS.match(line, m.end())
        if not in_front or not follows or first and m["sign"] == "+":
            continue
        said = ("" if first else "; ") + ("" if m["sign"] == "+" else "no ")
        out += [line[at:m.start()] if first else line[at:m.start()].rstrip(), said]
        at = follows.end()
    return "".join((*out, line[at:])) if out else line


def under_titles(text: str, known: Known) -> str:
    """「FHx:⏎melanoma」：標題自己一行時，下面每一行都算在裡面，到空白行、下一個標題或日期為止（使用者定案 2027-01-02）。"""
    lines, said, ask = text.split("\n"), "", False
    for n, line in enumerate(lines):
        if title := _TITLE.fullmatch(line):
            ask = bool(title["ask"])
            said = "FHx: " if title["kin"] else "r/o " if ask else "denied "
            continue
        colon = _BEFORE_COLON.match(line) if said else None
        if not said or not line.strip() or _TITLE_ENDS.match(line) or colon and not _is_known(known, colon["it"]):
            said = ""
            continue
        item = _NUMBERED.match(line)
        begins = item.end() if item else 0
        if not (ask and line[:begins].strip()[:1].isdigit()):           # 編號的鑑別診斷本來就會一項一項接下去
            lines[n] = line[:begins] + said + line[begins:]
    return "\n".join(lines)


def _items(line: str) -> str:
    """「1.濕疹2.香港腳」：第二項前面沒有空格。"""
    def item(m: re.Match[str]) -> str:
        n = int(m[1])
        return f" {n}. " if n == 2 or n > 2 and re.search(rf"(?<!\d){n - 1}[.、)]", m.string[:m.start()]) else m[0]
    return _GLUED_ITEM.sub(item, line)


def _signs(line: str, known: Known) -> str:
    """「+DM -HTN」「-DM, -HTN」：同一行有兩個以上、都是病名才算；一行一個的是項目符號。"""
    found = [m for m in _SIGNED.finditer(line) if known(m[2])]
    if len(found) < 2 or not any(m[1] != "+" for m in found):
        return line
    for m in reversed(found):
        line = f"{line[:m.start()]}{m[2]} ({'+' if m[1] == '+' else '-'}){line[m.end():]}"
    return line


def _boxes(text: str) -> str:
    """打勾的方框：沒有勾的是沒有；整份都沒有打勾、一行一個的只是項目符號。"""
    for pattern, new in _YES_NO:
        text = pattern.sub(new, text)
    checked, lines = re.search(_CHECKED, text), []
    for line in text.split("\n"):
        cut = "; " if len(re.findall(f"{_BOX}|{_CHECKED}", line)) > 1 else " "          # 一行好幾格：沒有勾的不能連累後面有勾的
        line = re.sub(rf"{_BOX}\s*(?=[A-Za-z一-鿿])", f"{cut}no " if checked or cut != " " else "", line)
        lines.append(re.sub(_CHECKED, cut, line))
    return "\n".join(lines)


def marks(text: str) -> str:
    """「①Eczema」「DMⅡ」：全形字換成一般字之前先做，不然會變成「1Eczema」「DMII」。"""
    if text.isascii():
        return text
    text = text.replace("廯", "癬")                  # 「足廯」：廯是米倉，病歷上只會是打錯
    text = _CIRCLED.sub(lambda m: f"{'' if not m.start() or m.string[m.start() - 1] == chr(10) else ' '}{ord(m[1]) - 0x245F}. ", text)
    return _ROMAN.sub(lambda m: " " + ("I", "II", "III", "IV", "V")[ord(m[1]) - 0x2160], text)


def _asked(said: str, known: Known, last: bool = False) -> bool:
    """整段就是被問的那一項（一個病名、過敏史）。「Known DM no⏎retinopathy」不是；後面沒有字了（`last`），前面多幾個字也是在答它。"""
    said = said[_NUMBERED.match(said).end():].rstrip()              # type: ignore[union-attr]
    return bool(_ASKED_ABOUT.fullmatch(said)) or any((last or start == 0) and end == len(said) for start, end, _entry in known(said))


def plain(text: str, known: Known) -> str:
    text = BILIRUBIN.sub("bilirubin", levels.plain(text))
    if _TYPED_EMPTY.search(text) and _TYPED_FULL.search(text):
        text = _TYPED_FULL.sub("☑", _TYPED_EMPTY.sub("□", text))
    if not text.isascii():
        if _IS_SIMPLIFIED.search(text):
            text = text.translate(_SIMPLIFIED)
        text = _GROWS.sub("", _same_characters(_RASH.sub("疹", text), known))
        text = _NOT_DONE.sub(lambda m: "沒有" if _coded(known, m.string, m.end(), "Z") or m.string[m.end():].startswith(("血液透析", "長期血液透析", "規則血液透析")) else m[0], text)
        for pattern, new in (*_WRONG, *_NAMES):
            text = pattern.sub(new, text)
        text = _items(text)
        text = _DM_TYPE.sub(r"第\1型", _ORGAN_CA.sub(r"\1癌", text))
        text = _A_BIT_HIGH.sub("血壓值", text)
        text = _TESTED.sub("陰性", _SCRAPED.sub("?", text))
        if re.search(f"{_BOX}|{_CHECKED}", text):
            text = _boxes(text)
        text = _NOT_BUT.sub(lambda m: f"不是{m[1]}，是" if known(m[1]) and _next(known, m.string, m.end()) else m[0], text)
        text = _before(_ASK, "疑似", text, known)
        text = _ASK_BEHIND.sub("?", text)
        text = _before(_SCREEN, "screening for ", text, known)
        text = re.sub(r"(?<!有)沒(?=[一-鿿]{2})(?!有)", lambda m: "沒有" if _next(known, m.string, m.end()) else m[0], text)
        text = _before(_KIN, "家人有", text, known)
        text = _GONE.sub(lambda m: m[0] if _NOT_YET.search(m.string[max(m.start() - 8, 0):m.start()]) else " resolved", text)
    if _SIGN.search(text):
        text = "\n".join(_signs_in_front(line, known) for line in text.split("\n"))
    text = _ASKED_LAST.sub(lambda m: f"{m['it']} (r/o)" if _is_known(known, m["it"]) else m[0], text)
    for pattern, new in _NONE:
        text = pattern.sub(new, text)
    text = _NEXT_ASKED.sub(lambda m: f"{m['was']}{m[2]}; " if _asked(m["was"], known) and _asked(m["it"], known) else m[0], text)
    text = _ANSWERED.sub(lambda m: f"{m['it']} (-)" if not _SEVERAL.search(m[0]) and _asked(m["it"], known, last=not m.string[m.end():].strip()) else m[0], text)
    if "-" in text or "−" in text:
        text = "\n".join(_signs(line, known) for line in text.split("\n"))
    text = _LIMB.sub(lambda m: ("right " if m[1] == "R" else "left ") + ("arm" if m[2] == "U" else "leg"), text)
    text = _TRANSPLANT.sub(lambda m: "transplant" if _GRAFTED.search(m.string[:m.start()]) else m[0], text)
    text = _TESTED_EN.sub(" (-)", text)
    text = _before(_ASK_EN, "r/o ", text, known)
    text = _SHORT_ASK.sub(lambda m: "probable " if m[1].lower() == "prob" else "possible ", text)
    text = _before(_KIN_EN, "father ", text, known)
    text = _KIN_BEHIND.sub(lambda m: f"{m['head']}family history of {m['it'].strip()}" if known(m["it"]) else m[0], text)
    text = _DRUG_ERUPTION.sub("drug eruption", _LUNG_OVERLAP.sub("", text))
    text = _TURNED.sub(r"\2 \1", _FIRST.sub(" resolved, ", text))
    text = _KIN_HAS.sub(lambda m: f"{m[1]} " if _next(known, m.string, m.end()) else m[0], text)
    text = _LAST_TIME.sub(lambda m: "history of " if _coded(known, m.string, m.end(), "O") else m[0], text)
    text = _ONCE.sub(lambda m: "history of " if _next(known, m.string, m.end()) else m[0], text)
    return _LIKELIER.sub(lambda m: " vs " if _next(known, m.string, m.end()) and any(end == len(before) for before in (m.string[max(0, m.start() - 40):m.start()].split("\n")[-1],) for _start, end, _entry in known(before)) else m[0], text)
