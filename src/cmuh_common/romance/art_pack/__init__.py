# -*- coding: utf-8 -*-
"""打包成文字模組的戀愛遊戲立繪(外審第 1 輪:診間電腦的更新器只送文字檔,PNG 送不到)。

每張立繪是一個模組 `<角色>_<性別>_<表情>.py`,裡面的 DATA 是 base64 的 WebP。
由 scripts/romance_art_pack.py 從 PNG 產生;讀取由 portrait.art_image() 負責。
"""
from __future__ import annotations

import base64
import importlib
import os
import re
from typing import Optional

_DIR = os.path.dirname(os.path.abspath(__file__))
_NAME = re.compile(r"^[a-z]+(_[mf])?(_[a-z]+)?$")


def has(name: str) -> bool:
    return bool(_NAME.match(name)) and os.path.isfile(os.path.join(_DIR, name + ".py"))


def load(name: str) -> Optional[bytes]:
    """立繪的 WebP 位元組;沒有這張就回 None。"""
    if not has(name):
        return None
    mod = importlib.import_module(f"{__name__}.{name}")
    return base64.b64decode(getattr(mod, "DATA", ""))


def names() -> list:
    return sorted(fn[:-3] for fn in os.listdir(_DIR) if fn.endswith(".py") and fn != "__init__.py")
