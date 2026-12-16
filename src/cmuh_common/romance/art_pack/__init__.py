# -*- coding: utf-8 -*-
"""戀愛遊戲立繪(每張 `<角色>_<性別>_<表情>`)。讀取由 portrait.art_image() 負責。

[2026-12-16] 圖檔不再是 base64 的 .py:放在 assets/romance/art/,由 romance/assets.py 在背景下載
(索引 asset_index.py)。這裡只是查詢介面:has() = 索引裡有這張,load() = 已經下載好的內容。
"""
from __future__ import annotations

import re
from typing import Optional

from .. import assets

_NAME = re.compile(r"^[a-z]+(_[mf])?(_[a-z]+)?$")


def has(name: str) -> bool:
    return bool(_NAME.match(name)) and f"art/{name}" in assets.INDEX


def ready(name: str) -> bool:
    """這張已經下載好(還沒的話排到最前面去抓)。"""
    if not has(name):
        return False
    if assets.has(f"art/{name}"):
        return True
    assets.want(f"art/{name}")
    return False


def load(name: str) -> Optional[bytes]:
    """WebP 位元組;沒有這張、或還沒下載好回 None。"""
    return assets.load(f"art/{name}") if has(name) else None


def names() -> list:
    return assets.names("art")
