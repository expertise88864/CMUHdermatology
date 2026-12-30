"""身體部位：從官方英文名稱看出一個代碼是哪些部位，也看得懂使用者打的「右腳」「鼻子」。

部位存成一個整數，每個位元是一個部位。左右以病人自身為準；沒有寫左右的代碼（unspecified）
不屬於任何一邊，圖上就點不到。
"""
from __future__ import annotations

import re

from .quick import rule

_MIDDLE = ("scalp", "forehead", "face", "nose", "lip", "neck", "chest", "abdomen", "back", "buttock", "groin", "genital")
_SIDED = ("eyelid", "ear", "shoulder", "axilla", "upperarm", "elbow", "forearm", "wrist", "hand", "finger",
          "hip", "thigh", "knee", "lowerleg", "ankle", "foot", "toe")
REGIONS = (*_MIDDLE, *(f"{name}_{side}" for name in _SIDED for side in "rl"))
_BIT = {name: 1 << n for n, name in enumerate(REGIONS)}

_ARM = "shoulder upperarm elbow forearm wrist hand finger"
_LEG = "hip thigh knee lowerleg ankle foot toe"
_TRUNK = "chest abdomen back buttock groin"

#: 英文名稱裡的說法 → 部位。長的、範圍大的先看，看到的就從名稱裡拿掉，免得「lower leg」又算成「leg」
_ENGLISH = tuple((rule(rf"\b(?:{pattern})\b"), names.split()) for pattern, names in (
    (r"(?:back wall of|posterior) thorax|(?:upper|lower) back(?: and pelvis)?|sacral region|contiguous site of back|back(?=\s*$)", "back"),
    (r"(?:front wall of|anterior) thorax|chest(?: wall)?|breasts?|thorax", "chest"),
    (r"abdominal wall|abdomen|umbilicus", "abdomen"),
    (r"buttocks?|ischi(?:um|al(?: tuberosity)?)|anus|anal skin|perianal skin", "buttock"),
    (r"groin|inguinal region", "groin"),
    (r"perineum|penis|scrotum(?: and testes)?|vulva|vagina|genital(?: organs?| region)?|female genitalia|male genitalia", "genital"),
    (r"trunk", _TRUNK),
    (r"axillae?", "axilla"), (r"scapular region", "shoulder"),
    (r"upper arm", "upperarm"), (r"forearm", "forearm"), (r"elbow", "elbow"), (r"wrist", "wrist"),
    (r"(?:ring |index |middle |little )?fingers?(?: \(nail\))?|thumb(?: \(nail\))?", "finger"),
    (r"hand|palm", "hand"), (r"shoulder(?! (?!bilateral))", "shoulder"),
    (r"upper (?:limb|extremity)|arm", _ARM),
    (r"lower leg|calf|shanks?|shins?", "lowerleg"), (r"thigh", "thigh"), (r"knee", "knee"), (r"ankle|(?:medial |lateral )?malleol(?:us|i|ar)", "ankle"),
    (r"hallux|big toe|(?:great |lesser )?toes?(?: \(nail\))?(?:\(s\))?", "toe"), (r"foot|heel|midfoot|sole", "foot"), (r"hip", "hip"),
    (r"lower (?:limb|extremity)|leg", _LEG),
    (r"eyelids?(?: and periocular area)?|canthus|periorbital", "eyelid"), (r"ears?|auricular canal|auricle|earlobe|pinna", "ear"),
    (r"scalp|occiput|vertex", "scalp"), (r"forehead", "forehead"), (r"ala nasi|nasal (?:ala|tip|bridge|dorsum)|nose|nasal", "nose"), (r"lips?|oral cavity", "lip"),
    (r"cheek|chin|temples?|eyebrows?|temporomandibular area", "face"), (r"face", "face forehead"), (r"head", "scalp forehead face"),
    (r"neck|throat", "neck"),
))
_SAME_THING = rule(  # 不是在說部位的字
    r"with(?:out)? damage to nails?|with(?:out)? foreign body|with(?:out)? penetration.*?cavity|including \w+"
    r"|\(?any part\)?, except ear drum|\[any part,? except buttock\]")


def without_places(text: str) -> str:
    """把部位的字拿掉，剩下的。"""
    text = re.sub(r"(?<=[a-z]{3})s\b", "", text)
    for pattern, _names in _ENGLISH:
        text = pattern.sub(" ", text)
    return text


def without_words(word: str) -> str:
    """同上，中文的；`word` 要先經過 `words.clean`。"""
    return _WORD.sub("", word)


def from_english(name: str) -> int:
    text, _, without = _SAME_THING.sub(" ", name.lower()).partition("except")
    if without:                         # 「上肢，手腕及手部除外」
        return from_english(text) & ~from_english(without + " bilateral")
    sides = [side for side, word in (("r", "right"), ("l", "left")) if re.search(rf"\b{word}\b", text)]
    if "bilateral" in text:
        sides = ["r", "l"]
    found = 0
    for pattern, names in _ENGLISH:
        text, count = pattern.subn(" ", text)
        if count:
            for region in names:
                for key in ([region] if region in _MIDDLE else [f"{region}_{side}" for side in sides]):
                    found |= _BIT[key]
    return found


_AROUND = rule(r"\b(?:right|left|bilateral|both|of|on|over|the|at|in)\b", re.I)


_ONE_LETTER = rule(r"\b([lr])t?\b\.?\s+(?=([a-z]+))")


def _side(match: re.Match[str]) -> str:
    """「l leg」「rt. arm」：後面接著部位時才是左右。"""
    return ("left " if match[1] == "l" else "right ") if from_english(match[2] + " bilateral") else match[0]


def split_english(text: str) -> tuple[str, int]:
    """「cellulitis of left leg」→（cellulitis, 左腿到左腳）。沒寫左右就兩邊都算；沒寫部位是 0。"""
    text = _ONE_LETTER.sub(_side, text.lower())
    mask = from_english(text if re.search(r"\b(?:right|left)\b", text) else text + " bilateral")
    if mask:
        for pattern, _names in _ENGLISH:
            text = pattern.sub(" ", text)
    return " ".join(_AROUND.sub(" ", text).split()), mask


#: 使用者會打的說法。「足」代表腳：`words.clean` 把「腳」都改成「足」了
_CHINESE = {
    "頭皮": "scalp", "頭": "scalp forehead face", "額頭": "forehead", "額": "forehead", "臉頰": "face", "臉": "face forehead nose lip",
    "下巴": "face", "鼻": "nose", "嘴唇": "lip", "唇": "lip", "嘴": "lip", "眼皮": "eyelid", "眼瞼": "eyelid", "上眼皮": "eyelid",
    "下眼皮": "eyelid", "眼睛": "eyelid", "耳朵": "ear", "耳": "ear", "脖": "neck", "頸": "neck", "胸口": "chest", "前胸": "chest",
    "胸": "chest", "乳房": "chest", "肚": "abdomen", "腹": "abdomen", "肚臍": "abdomen", "背": "back", "後背": "back", "腰": "back",
    "薦骨": "back", "屁股": "buttock", "坐骨": "buttock", "臀": "buttock", "肛門": "buttock", "鼠蹊": "groin", "腹股溝": "groin", "生殖器": "genital",
    "會陰": "genital", "陰囊": "genital", "陰莖": "genital", "龜頭": "genital", "陰唇": "genital", "身體": _TRUNK, "軀幹": _TRUNK,
    "肩膀": "shoulder", "肩": "shoulder", "腋下": "axilla", "腋窩": "axilla", "腋": "axilla", "上臂": "upperarm", "手肘": "elbow",
    "肘": "elbow", "前臂": "forearm", "手腕": "wrist", "腕": "wrist", "手掌": "hand", "手背": "hand", "手": "hand finger wrist",
    "手指": "finger", "指頭": "finger", "拇指": "finger", "手臂": "upperarm elbow forearm", "上肢": _ARM,
    "髖": "hip", "大腿": "thigh", "膝蓋": "knee", "膝": "knee", "小腿": "lowerleg", "足踝": "ankle", "足": "foot toe ankle",
    "顴骨": "face", "法令紋": "face", "耳前": "face", "下頷": "face", "下頜": "face", "眉毛": "face", "眉心": "forehead", "眉間": "forehead", "太陽穴": "forehead", "人中": "lip",
    "眼周": "eyelid", "眼角": "eyelid", "眼尾": "eyelid", "後腦勺": "scalp", "枕部": "scalp", "虎口": "hand", "手心": "hand", "小指": "finger", "指縫": "finger", "膕窩": "knee", "膝窩": "knee", "胯下": "groin",
    "足小指": "toe", "足心": "foot", "趾縫": "toe", "足趾": "toe", "趾": "toe", "足跟": "foot", "足底": "foot", "足背": "foot", "足掌": "foot", "腿": "thigh knee lowerleg", "下肢": _LEG,
}
CHINESE = tuple(sorted(_CHINESE, key=len, reverse=True))
_WORD = rule("(右|左|雙)?(" + "|".join(CHINESE) + ")(?:部|子)?")


def _mask(match: re.Match[str]) -> int:
    sides = {"右": "r", "左": "l"}.get(match[1], "rl")
    return sum(_BIT[key] for region in _CHINESE[match[2]].split()
               for key in ([region] if region in _MIDDLE else [f"{region}_{side}" for side in sides]))


def from_word(word: str) -> tuple[int, int]:
    """「右腳」「鼻子」是哪些部位、其中最主要的是哪個（腳也算到腳趾，但主要是足部）；不是部位回 (0, 0)。

    `word` 要先經過 `words.clean`。
    """
    match = _WORD.fullmatch(word)
    if not match:
        return 0, 0
    main = _CHINESE[match[2]].split()[0]
    mask = _mask(match)
    return mask, mask & sum(value for name, value in _BIT.items() if name.split("_")[0] == main)


def bit(region: str) -> int:
    return _BIT[region]


_NAMES: dict[str, str] = dict(zip((*_MIDDLE, *_SIDED), (
    "頭皮 額頭 臉部 鼻子 嘴唇 頸部 胸部 腹部 背部 臀部 鼠蹊 生殖器 "
    "眼瞼 耳朵 肩部 腋下 上臂 手肘 前臂 手腕 手部 手指 髖部 大腿 膝部 小腿 腳踝 足部 腳趾").split(), strict=True))


def label(region: str) -> str:
    name, _, side = region.partition("_")
    return {"r": "右", "l": "左"}.get(side, "") + _NAMES[name]
