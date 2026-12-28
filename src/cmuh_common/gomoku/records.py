# -*- coding: utf-8 -*-
"""五子棋戰績(各電腦 settings/gomoku_stats.json)。

只記「對電腦」的完整對局:各難度 × 規則的勝/敗/和與連勝。用了「提示」的那一局不列入;
中途按新局或關視窗不算輸。兩人對下只記下了幾盤。
"""
from __future__ import annotations

import logging

from . import ai, engine

RESULTS = ("win", "loss", "draw")


def record_key(level: str, rule: str) -> str:
    return f"{level}|{rule}"


def empty_row() -> dict:
    return {"win": 0, "loss": 0, "draw": 0, "streak": 0, "best_streak": 0}


def empty() -> dict:
    return {"vs": {}, "two_player": 0}


def _int(v) -> int:
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return 0


def normalize(d) -> dict:
    out = empty()
    if not isinstance(d, dict):
        return out
    vs = d.get("vs")
    if isinstance(vs, dict):
        for k, row in vs.items():
            level, _, rule = str(k).partition("|")
            if level in ai.LEVELS and rule in engine.RULES and isinstance(row, dict):
                out["vs"][k] = {f: _int(row.get(f, 0)) for f in empty_row()}
    out["two_player"] = _int(d.get("two_player", 0))
    if d.get("last") in RESULTS:
        out["last"] = d["last"]
    prefs = d.get("prefs")
    if isinstance(prefs, dict):          # 上次的選擇(UI 自己再驗證)
        out["prefs"] = {k: prefs[k] for k in ("opponent", "side", "rule", "size", "theme") if k in prefs}
    return out


def add_result(stats: dict, level: str, rule: str, result: str, *, hinted: bool) -> bool:
    """記一局對電腦的結果;回傳有沒有列入戰績。"""
    if hinted or result not in RESULTS or level not in ai.LEVELS or rule not in engine.RULES:
        return False
    row = stats["vs"].setdefault(record_key(level, rule), empty_row())
    row[result] += 1
    stats["last"] = result                 # 上一局誰贏:阿急來作客時會提起
    if result == "win":
        row["streak"] += 1
        row["best_streak"] = max(row["best_streak"], row["streak"])
    else:
        row["streak"] = 0
    return True


def add_two_player(stats: dict) -> None:
    stats["two_player"] = stats.get("two_player", 0) + 1


def load(path: str) -> tuple:
    """回傳 (stats, 可不可以存)。檔案暫時讀不到時不存,以免蓋掉紀錄。"""
    from ..atomic_io import safe_load_json_ex
    data, status = safe_load_json_ex(path, None)
    if status == "error":
        logging.warning("[五子棋] 戰績檔暫時讀不到，本次不存檔")
        return empty(), False
    return normalize(data), True


def save(path: str, stats: dict) -> None:
    try:
        from ..atomic_io import atomic_write_json
        atomic_write_json(path, stats)
    except Exception:  # noqa: BLE001
        logging.warning("[五子棋] 存戰績失敗", exc_info=True)
