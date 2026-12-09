# -*- coding: utf-8 -*-
"""打包成文字模組的戀愛遊戲劇情演出圖(CG;使用者 2026-12-09 交付)。

每張圖是一個模組 `<id>.py`(顧言澈／汐的圖是 `<id>_m` / `<id>_f`),DATA 是 base64 的 WebP。
由 scripts/romance_cg_pack.py 從 PNG 產生;劇本在台詞後面加 {"cg": id} 指定從哪一句開始顯示。
"""
from __future__ import annotations

import base64
import importlib
import os
import re
from typing import Optional

_DIR = os.path.dirname(os.path.abspath(__file__))
_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


def has(name: str) -> bool:
    return bool(_NAME.match(name)) and os.path.isfile(os.path.join(_DIR, name + ".py"))


def resolve(cg: str, li: str) -> Optional[str]:
    """劇本的 id → 打包名稱:有分對象性別的(顧言澈／汐)用 <id>_<性別>,沒有就用 id 本身。"""
    for name in (f"{cg}_{li}", cg):
        if has(name):
            return name
    return None


def load(name: str) -> Optional[bytes]:
    """演出圖的 WebP 位元組;沒有這張就回 None。"""
    if not has(name):
        return None
    mod = importlib.import_module(f"{__name__}.{name}")
    return base64.b64decode(getattr(mod, "DATA", ""))


def names() -> list:
    return sorted(fn[:-3] for fn in os.listdir(_DIR) if fn.endswith(".py") and fn != "__init__.py")
