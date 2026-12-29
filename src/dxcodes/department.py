"""主程式設定的科別 → 診斷碼要認哪幾科的縮寫、讀病歷時可不可以先勾。

使用者定案（2026-12-28）：沒有自己選過縮寫科別的，跟著主程式的科別；預設的皮膚科不變。
一科要先通過考題才可以先勾，還沒通過的只列出來給醫師自己選。
"""
from __future__ import annotations

from collections.abc import Iterable

from .specialty import DEFAULT, EMERGENCY, GENERAL, NAMES, SKIN, clean
from .quick import rule

#: 科別名稱裡有這些字 → 認哪幾科；可以同時中好幾條（兒童神經科＝兒科＋神經）
_WORDS = tuple((rule(words), names) for words, names in (
    ("皮膚|植髮|美容|美顏", (SKIN,)), ("整形", ("骨科與復健",)), ("代謝|內分泌|三高|體重|減重", ("內分泌與代謝",)), ("心臟", ("心臟血管",)), ("胸腔|呼吸|戒菸", ("胸腔",)), ("消化|腸|肝膽", ("腸胃肝膽",)),
    ("腎|泌尿", ("腎臟泌尿",)), ("神經|失智|妥瑞|腦性", ("神經",)), ("精神|身心|心智|自閉|情緒", ("精神",)), ("骨(?!盆)|復健|傷科|關節|脊", ("骨科與復健",)), ("風濕", ("風濕免疫",)), ("眼", ("眼科",)),
    ("耳鼻喉|咽喉|聽覺|口腔|牙|顎", ("耳鼻喉",)), ("婦|產(?!後新冠)|孕|女性", ("婦產",)), ("腫瘤|癌|血液", ("血液與腫瘤",)), ("感染|疫苗|新冠|染疫", ("感染",)),
    ("家庭醫|家庭暨|老人|高齡|緩和|職業|一般內科|一般科", ("家醫與老年",)), ("兒|小兒|發展", ("兒科與先天",)), ("一般外科|急症外科", ("腸胃肝膽", "血液與腫瘤")), ("急診", (EMERGENCY,)),
))
#: 通過考題、可以先勾的科別
OPEN = frozenset(NAMES)


def follow(department: str) -> tuple[str, ...]:
    """主程式的科別要認哪幾科的縮寫；看不出來的（營養科、放射診療科）只認通用的。"""
    found = {name for words, names in _WORDS if words.search(department) for name in names}
    return tuple(name for name in NAMES if name == GENERAL or name in found)


def chosen(saved: object, older: object = None, department: str = "") -> tuple[str, ...]:
    """`saved`：快查的設定檔；`older`：以前存在主程式設定檔的；`department`：主程式現在的科別。"""
    saved = saved if isinstance(saved, dict) else {}
    ticked = clean(saved.get("specialties", older))
    return follow(department) if department and ticked == DEFAULT and not saved.get("chosen") else ticked


def may_tick(ticked: Iterable[str]) -> bool:
    """這幾科都通過考題了，或裡面有皮膚科。"""
    ticked = set(ticked)
    return SKIN in ticked or ticked <= OPEN
