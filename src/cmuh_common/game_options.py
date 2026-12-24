"""小遊戲上次選的難度（settings/game_options.json，和戰績放在同一個資料夾）。"""
from __future__ import annotations

import logging
import os
from typing import Any

FILE = "game_options.json"


def _read(records_path: str) -> tuple[str, dict | None]:
    from .atomic_io import safe_load_json_ex
    path = os.path.join(os.path.dirname(os.path.abspath(records_path)), FILE)
    try:
        data, status = safe_load_json_ex(path, None)
    except Exception:  # noqa: BLE001
        return path, None
    return path, None if status == "error" else data if isinstance(data, dict) else {}


def level(records_path: str, game_id: str, allowed: Any, default: str = "normal") -> str:
    """上次選的難度；沒選過或這個遊戲沒有那一級就是 `default`。"""
    chosen = (_read(records_path)[1] or {}).get(game_id)
    return chosen if isinstance(chosen, str) and chosen in allowed else default


def set_level(records_path: str, game_id: str, value: str) -> None:
    path, data = _read(records_path)
    if data is None or data.get(game_id) == value:
        return
    try:
        from .atomic_io import atomic_write_json
        atomic_write_json(path, data | {game_id: value})
    except Exception:  # noqa: BLE001 — 記不住難度不能影響遊戲
        logging.warning("[小遊戲] 難度存不起來", exc_info=True)
