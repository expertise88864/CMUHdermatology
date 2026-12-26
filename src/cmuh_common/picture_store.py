# -*- coding: utf-8 -*-
"""休閒模式的小圖畫一次就存起來，下次開程式直接讀（畫 16 張要半秒，讀只要幾十毫秒）。

檔名帶著畫圖程式的內容代碼，程式改過就會重畫。存不進去也沒關係，只是每次重畫。
"""
from __future__ import annotations

import functools
import logging
import os
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

_HERE = Path(__file__).parent
_DRAWN_BY = ("game_pictures.py", "cardart.py", "card_figures.py", "tablegames/checkers_art.py",
             "desk_pet/catalog.py", "desk_pet/furniture.py", "desk_pet/nest.py", "desk_pet/sprites.py")


@functools.lru_cache(maxsize=1)
def _drawn_by() -> str:
    code = 0
    for name in _DRAWN_BY:
        code = zlib.crc32((_HERE / name).read_bytes(), code)
    return f"{code:08x}"


def _folder() -> Path:
    from .paths import get_assets_dir
    return Path(get_assets_dir()) / "tiles"


def picture(name: str, scale: float, make: Callable[[str, float], Any]) -> Any:
    """存過就讀，沒有就用 `make` 畫好再存。"""
    try:
        path = _folder() / f"{name}-{round(scale * 1000)}-{_drawn_by()}.png"
        if path.is_file():
            from PIL import Image
            with Image.open(path) as saved:
                saved.load()
                return saved.convert("RGBA")
    except Exception:  # noqa: BLE001 — 檔案壞了就重畫
        logging.debug("[小圖] %s 讀不出來，重畫", name, exc_info=True)
    drawn = make(name, scale)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(f".{os.getpid()}.part")
        drawn.save(part, "PNG", compress_level=1)
        os.replace(part, path)
        for old in path.parent.glob(f"{name}-*.png"):
            if not old.stem.endswith(_drawn_by()):          # 舊版程式畫的
                old.unlink()
    except Exception:  # noqa: BLE001
        logging.debug("[小圖] %s 沒有存起來", name, exc_info=True)
    return drawn
