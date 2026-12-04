# -*- coding: utf-8 -*-
"""踩地雷最佳紀錄與每日挑戰(各電腦 settings/minesweeper_stats.json)。

用了「提示」的那一局不列入紀錄;每日挑戰一天只記第一次完成的成績(之後可以再玩,但不改紀錄)。
"""
from __future__ import annotations

import logging
from typing import Optional

KEEP = 5            # 每個項目保留前 5 名
DAILY_KEEP = 60     # 每日挑戰保留最近 60 天


def record_key(mode_id: str, diff: str, no_guess: bool) -> str:
    return f"{mode_id}|{diff}|{'ng' if no_guess else 'std'}"


def empty() -> dict:
    return {"best": {}, "daily": {}, "played": 0, "won": 0}


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def normalize(d) -> dict:
    out = empty()
    if not isinstance(d, dict):
        return out
    best = _dict(d.get("best"))
    for k, rows in best.items():
        if isinstance(k, str) and isinstance(rows, list):
            ok = []
            for r in rows:
                try:
                    ok.append({"secs": round(float(r["secs"]), 1), "date": str(r.get("date", ""))})
                except (TypeError, ValueError, KeyError):
                    continue
            out["best"][k] = sorted(ok, key=lambda r: r["secs"])[:KEEP]
    daily = _dict(d.get("daily"))
    for day, secs in daily.items():
        try:
            out["daily"][str(day)] = round(float(secs), 1)
        except (TypeError, ValueError):
            continue
    prefs = d.get("prefs")
    if isinstance(prefs, dict):          # 上次選的玩法/難度/外觀(UI 自己再驗證)
        out["prefs"] = {k: prefs[k] for k in ("mode", "diff", "no_guess", "theme", "custom") if k in prefs}
        cust = out["prefs"].get("custom")
        if not (isinstance(cust, list) and len(cust) == 3 and all(isinstance(v, int) for v in cust)):
            out["prefs"].pop("custom", None)
    for k in ("played", "won"):
        try:
            out[k] = max(0, int(d.get(k, 0)))
        except (TypeError, ValueError):
            pass
    return out


def add_result(stats: dict, key: str, secs: float, day: str, *, won: bool, hinted: bool,
               daily: bool = False) -> Optional[int]:
    """記一局。回傳這局在該項目的名次(1 起算);沒進榜或不列入紀錄回 None。"""
    stats["played"] = stats.get("played", 0) + 1
    if not won:
        return None
    stats["won"] = stats.get("won", 0) + 1
    if hinted:
        return None
    secs = round(float(secs), 1)
    if daily:
        if day in stats["daily"]:
            return None
        stats["daily"][day] = secs
        for old in sorted(stats["daily"])[:-DAILY_KEEP]:
            del stats["daily"][old]
        return 1
    rows = stats["best"].setdefault(key, [])
    rows.append({"secs": secs, "date": day})
    rows.sort(key=lambda r: r["secs"])
    del rows[KEEP:]
    for rank, r in enumerate(rows, 1):
        if r["secs"] == secs and r["date"] == day:
            return rank
    return None


def load(path: str) -> tuple:
    """回傳 (stats, 可不可以存)。檔案暫時讀不到時不存,以免蓋掉紀錄。"""
    from ..atomic_io import safe_load_json_ex
    data, status = safe_load_json_ex(path, None)
    if status == "error":
        logging.warning("[踩地雷] 紀錄檔暫時讀不到，本次不存檔")
        return empty(), False
    return normalize(data), True


def save(path: str, stats: dict) -> None:
    try:
        from ..atomic_io import atomic_write_json
        atomic_write_json(path, stats)
    except Exception:  # noqa: BLE001
        logging.warning("[踩地雷] 存紀錄失敗", exc_info=True)
