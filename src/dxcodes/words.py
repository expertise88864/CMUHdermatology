"""把名稱和使用者打的字整理成同一種寫法，搜尋才對得起來。整本一次處理，所以全部用整串取代。"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from functools import lru_cache

from .quick import rule

#: 異體字、常見的不同寫法；官方名稱與使用者打的字都改成右邊這個（「性」會去掉，「性傳染病」先換掉，不然「傳染病」會變成 A64）
_PHRASES = (("性傳染病", "花柳病"), *zip("皰溼癥臺霉跖痲廇粘淤佔腳庖蘚鷄", "疱濕症台黴蹠麻瘤黏瘀占足疱癬雞", strict=True), *((c, "") for c in "性之的氏"),
            ("右側", "右"), ("左側", "左"), ("雙側", "雙"), ("顏面", "臉"), ("眼臉", "眼瞼"), ("瘜肉", "息肉"), ("青春痘", "痤瘡"),
            ("粉刺", "痤瘡"), ("蛇皮", "蛇"), ("發炎", "炎"), ("泡疹", "疱疹"), ("皮膚炎炎", "皮膚炎"),
            # 常見錯字：不改的話「尋麻疹」會認成麻疹（B05.9）
            ("尋麻疹", "蕁麻疹"), ("組職炎", "組織炎"), ("異味皮膚炎", "異位皮膚炎"), ("接解皮膚炎", "接觸皮膚炎"),
            ("天泡瘡", "天疱瘡"), ("狼倉", "狼瘡"), ("疥蒼", "疥瘡"))
#: 同一個字的兩種說法：寫哪一種都認得另一種；沒有 `_TWO_WAYS` 裡的字就不用一個一個找
_SAME = (("前列腺", "攝護腺"), ("僧帽瓣", "二尖瓣"), ("副睾", "副睪"), ("附睪", "副睪"), ("睾丸", "睪丸"), ("機能", "功能"), ("減退", "低下"), ("帕金森", "巴金森"),
            ("纖維顫動", "顫動"), ("纖顫", "顫動"), ("震顫", "顫抖"), ("小板減少", "小板低下"), ("血球減少", "血球低下"), ("高脂血", "高血脂"), ("姿態", "姿勢"),
            ("強直", "僵直"), ("脊柱", "脊椎"), ("肌膜", "筋膜"), ("發育遲緩", "發展遲緩"), ("痹", "痺"), ("末梢神經", "周邊神經"), ("維他命", "維生素"), ("瘺", "瘻"),
            ("心律不齊", "心律不整"), ("早搏", "早期收縮"), ("早期搏動", "早期收縮"))
_TWO_WAYS = frozenset("列僧睾附機減帕纖震脂態直柱膜遲痹梢命瘺齊搏")
_NOT_CHINESE = rule(r"[^\u4e00-\u9fff\n|]+")
_ASCII_NOT_CHINESE = bytes(n for n in range(128) if chr(n) not in "\n|")
_LATIN = bytes(n if chr(n) in "abcdefghijklmnopqrstuvwxyz0123456789\n|" else 32 for n in range(256))    # 其他都當空白
_OWNER = rule(r"['’]s\b")


def _unified(text: str) -> str:
    for a, b in _PHRASES:
        text = text.replace(a, b)
    if not _TWO_WAYS.isdisjoint(text):
        for a, b in _SAME:
            text = text.replace(a, b)
    return text


def clean(text: str) -> str:
    return _unified(unicodedata.normalize("NFKC", text).lower())


def chinese(text: str) -> str:
    """只留中文；「|」和換行保留，用來分開不同的名稱。`text` 是官方資料，全形字在打包時已經處理過。"""
    text = text.encode("utf-8").translate(None, _ASCII_NOT_CHINESE).decode("utf-8")        # 先去掉英數標點，比整串用正規式快很多
    return _unified(_NOT_CHINESE.sub("", text))


def latin(text: str) -> str:
    """只留英數字，每個字前後都有一個空白，所以「空白＋開頭」就能找字首；「|」和換行保留。"""
    text = "\n".join(line if line.isascii() else unicodedata.normalize("NFKD", line).replace("\u0301", "")
                     for line in text.split("\n"))             # é → e
    text = _OWNER.sub("", text.lower())
    text = text.encode("ascii", "replace").translate(_LATIN).decode("ascii").replace("|", " | ").replace("\n", " \n ")
    text = f" {text} "
    while "  " in text:
        text = text.replace("  ", " ")
    return text


_IRREGULAR = {"nevi": "nevus", "lscs": "lscs", "emboli": "embolus", "thrombi": "thrombus", "calculi": "calculus", "fungi": "fungus", "verruce": "verruca",
              "acuminata": "acuminatum", "metastases": "metastasis", "diagnoses": "diagnosis", "feet": "foot", "diabetic": "diabetes", "diab": "diabetes", "syphilitic": "syphilis", "syphylis": "syphilis", "ii": "2", "iii": "3", "1st": "first", "2nd": "second", "3rd": "third", "teeth": "tooth", "lice": "louse"}


@lru_cache(maxsize=1 << 17)
def root(word: str) -> str:
    """英文字的單數、美式寫法；只用來比對，不必是真的字。"""
    if word in ("aed", "aeds"):             # 抗癲癇藥；不可以變成 EDS（Ehlers-Danlos）
        return "aed"
    word = word.replace("ae", "e").replace("oe", "e")
    if word in _IRREGULAR:
        return _IRREGULAR[word]
    if len(word) < 4:
        return word
    for end, short in (("omata", "oma"), ("oses", "osis"), ("our", "or"), ("ies", "y")):
        if word.endswith(end) and len(word) > len(end) + 2:
            return word[:-len(end)] + short
    return word if not word.endswith("s") or word.endswith(("ss", "us", "is")) else word[:-1]


#: 比對病名時不看的字；「a」不能算，A 型肝炎要用
STOP = frozenset(("of", "the", "and", "or", "nos", "mellitus"))


def bag(text: str) -> str:
    """英文病名整理成和字的順序無關的樣子：「Keratosis, pilaris」和「pilaris keratosis」一樣。"""
    return key(latin(text).split())


def key(parts: Iterable[str]) -> str:
    """同 `bag`，但字已經用 `latin` 整理好、切開了。"""
    found = {*map(root, parts)} - STOP
    return " ".join(sorted(found)) if len(found) > 1 else next(iter(found), "")


#: 和別的字連在一起時意思很清楚的縮寫；展開之後才查得到官方索引（paroxysmal afib、gestational DM）
SHORT = {short: tuple(full.split()) for short, full in (pair.split(":") for pair in (
    "afib:atrial fibrillation,af:atrial fibrillation,dm:diabetes,htn:hypertension,hbp:hypertension,ckd:chronic kidney disease,esrd:end stage renal disease,chf:congestive heart failure,"
    "hf:heart failure,ca:cancer,oa:osteoarthritis,ra:rheumatoid arthritis,tb:tuberculosis,fx:fracture,mi:myocardial infarction,copd:chronic obstructive pulmonary disease,"
    "dvt:deep vein thrombosis,uti:urinary tract infection,hep:hepatitis,inf:infection,gi:gastrointestinal,bcc:basal cell carcinoma,scc:squamous cell carcinoma,"
    "sle:systemic lupus erythematosus,cad:coronary artery disease,cva:stroke,gn:glomerulonephritis,lc:liver cirrhosis,mets:metastasis,chr:chronic,ac:acute,"
    "synd:syndrome,sx:syndrome,dz:disease,def:deficiency,insuff:insufficiency,hx:history,abn:abnormal,obs:obstruction,preg:pregnancy,preg.:pregnancy").split(","))}


def spelled_out(parts: Iterable[str]) -> list[str]:
    return [full for part in parts for full in SHORT.get(part, (part,))]


def tokens(query: str) -> dict[str, str]:
    """使用者打的字 → 一個一個的詞（整理過的: 原本打的）；中文和英文、代碼黏在一起時會分開。"""
    typed = _OWNER.sub("", unicodedata.normalize("NFKC", query))
    parts = (part.rstrip(".") for part in re.findall(r"[\u4e00-\u9fff]+|[A-Za-z0-9][A-Za-z0-9.]*", typed))
    return {clean(part): part for part in parts if clean(part)}
