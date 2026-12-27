# -*- coding: utf-8 -*-
"""寫實人物照(使用者 2026-12-09 第二季交接:工作全身、下班／第二情境、神情特寫各一張)。

打包在 cg_pack 的 ph_<角色>_<work|off|close>(顧言澈／顧言汐是 ph_gu_<m|f>_...)。說話的人有照片就以
相片卡片取代插畫立繪(ui._portrait_pil);沒有照片的角色(舊線的喬映、寧夏)照舊用插畫。
挑哪一張:臉紅、溫柔、難過、驚訝 → 特寫;其他表情看場景,工作場所用工作照,下班場所用便服照。
第二季 15 位另有害羞照 ph_<角色>_blush(使用者 2026-12-10):臉紅的台詞優先用它,沒有才用特寫。
"""
from __future__ import annotations

from typing import Optional

from . import cg_pack

VARIANTS = ("work", "off", "close")
CLOSE_EXPRS = {"blush", "tender", "sad", "surprised"}
WORK_SCENES = {"meeting", "corridor_dusk", "oncall_night", "clinic", "office", "lab_rain", "hall", "site_dusk",
               "vending_night", "biopsy_room", "s2_bench", "s2_biopsy", "s2_rehab", "s2_ot", "s2_stairs", "s2_case",
               "s2_lounge", "s2_station"}


# 相片卡片從照片多高的地方開始裁(比例);全身照預設 .02、特寫 .10。姿勢特別的另外調(沈岸的工作照是蹲著的)
CROP_TOP = {"ph_shen_work": .22}


#: 從情境圖借一張臉當卡片（長篇的對話多，一個人只有兩三種神情不夠）：左、上、寬，都是比例
FACE_BOX = {"s2_bai_chair": (.32, .0, .66), "s2_bai_invite": (.14, .0, .72), "s2_bai_afterkiss": (.36, .0, .60),
            "s2_zhu_cart": (.18, .0, .62), "s2_zhu_count": (.20, .02, .66), "s2_zhu_wait": (.22, .04, .64),
            "s2_lin_shoulder": (.20, .0, .50)}


def borrowed(pair: Optional[tuple], scene: str) -> Optional[str]:
    """`pair` 是（工作場景用的, 其他場景用的）情境圖或這個人的另一張照片（ph_ 開頭）；沒有、或還沒下載好就 None（照平常的規則挑）。"""
    name = pair[0 if scene in WORK_SCENES else 1] if pair else ""
    return name if name and (name in FACE_BOX or name.startswith("ph_")) and cg_pack.ready(name) else None


def crop_top(name: str) -> float:
    if name in CROP_TOP:
        return CROP_TOP[name]
    return .10 if name.endswith("_close") else .05 if name.endswith("_blush") else .02


def _base(who: str, gender: str) -> str:
    return f"ph_gu_{gender}" if who == "gu" else f"ph_{who}"


def variant_for(expr: str, scene: str) -> str:
    if expr in CLOSE_EXPRS:
        return "close"
    return "work" if scene in WORK_SCENES else "off"


def photo_name(who: str, gender: str, expr: str, scene: str) -> Optional[str]:
    """這句台詞要用的照片(cg_pack 名稱);這個角色沒有照片就回 None。缺某一張時用同一人的其他張。"""
    if not who or who == "me":
        return None
    base = _base(who, gender)
    first = variant_for(expr, scene)
    order = (("blush",) if expr == "blush" else ()) + (first,) + tuple(x for x in VARIANTS if x != first)
    names = [f"{base}_{v}" for v in order if cg_pack.has(f"{base}_{v}")]
    # 圖是背景下載的:想要的那張還沒到,先用同一人已經有的;一張都沒有就回想要的那張(讀不到時畫面退回插畫)
    return next((n for n in names if cg_pack.ready(n)), names[0] if names else None)


def has_photo(who: str) -> bool:
    return any(photo_name(who, g, "normal", "") for g in ("m", "f"))
