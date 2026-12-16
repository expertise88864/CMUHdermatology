# -*- coding: utf-8 -*-
"""戀愛遊戲的演出圖、手繪背景(bg_*)與寫實人物照(ph_*)。顧言澈／汐的圖是 `<id>_m` / `<id>_f`。

[2026-12-16] 圖檔不再是 base64 的 .py:放在 assets/romance/cg/,由 romance/assets.py 在背景下載
(索引 asset_index.py)。這裡只是查詢介面:has() = 索引裡有這張,load() = 已經下載好的內容。
"""
from __future__ import annotations

import re
from typing import Optional

from .. import assets

_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


def has(name: str) -> bool:
    return bool(_NAME.match(name)) and f"cg/{name}" in assets.INDEX


def ready(name: str) -> bool:
    """這張已經下載好(還沒的話排到最前面去抓)。"""
    if not has(name):
        return False
    if assets.has(f"cg/{name}"):
        return True
    assets.want(f"cg/{name}")
    return False


def resolve(cg: str, li: str) -> Optional[str]:
    """劇本的 id → 圖檔名稱:有分對象性別的(顧言澈／汐)用 <id>_<性別>,沒有就用 id 本身。"""
    for name in (f"{cg}_{li}", cg):
        if has(name):
            return name
    return None


def load(name: str) -> Optional[bytes]:
    """WebP 位元組;沒有這張、或還沒下載好回 None。"""
    return assets.load(f"cg/{name}") if has(name) else None


def names() -> list:
    return assets.names("cg")
