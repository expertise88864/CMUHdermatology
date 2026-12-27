"""「胡牌收藏」（使用者 2026-12-27）：二十種胡法，每一種留下你第一次胡到的那副牌和日期。

存在戰績檔的 `mahjong_book`：{名稱: {n: 胡過幾次, day: 第一次, tiles: [手牌, 吃碰槓…], tai: 那一次幾台}}。
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Any

from .. import game_art, game_records, game_table
from ..game_window import FONT
from .mahjong_tai import KINDS, TAI

KEY = "mahjong_book"
_INK, _SOFT, _GOLD = "#3b2f25", "#8a7460", "#a8730f"


def load(path: str) -> dict[str, dict]:
    """收藏到的；檔案讀不到就當作還沒有。"""
    rows = game_records._d((game_records._load(path) or {}).get(KEY))
    return {name: row for name, row in rows.items() if name in TAI and isinstance(row, dict)}


def add(path: str, game: Any, day: date) -> list[str]:
    """你胡了一副：記下來，回傳第一次胡到的那幾種。"""
    data = game_records._load(path)
    if data is None:                                            # 暫時讀不到：不能寫，以免蓋掉
        return []
    rows = dict(game_records._d(data.get(KEY)))
    new = []
    for name, _tai in game.result_tai:
        if name not in TAI:
            continue
        row = game_records._d(rows.get(name))
        if not row:
            new.append(name)
            row = {"day": day.isoformat(), "tai": sum(n for _name, n in game.result_tai),
                   "tiles": [sorted(game.hands[0]), *(list(m.tiles) for m in game.melds[0])]}
        rows[name] = row | {"n": game_records._int(row.get("n")) + 1}
    try:
        from ..atomic_io import atomic_write_json
        atomic_write_json(path, data | {KEY: rows})
    except Exception:  # noqa: BLE001 — 收藏存不了不能影響遊戲
        logging.warning("[麻將] 胡牌收藏寫入失敗", exc_info=True)
        return []
    return new


def draw(win: Any) -> None:
    """整頁的收藏，畫在牌桌上：四欄五列。"""
    rows, cv = load(win.records_path), win.cv
    cv.create_text(44, 52, text="胡牌收藏", anchor="w", fill="#fbf5e6", font=(FONT, win.fs(17), "bold"))
    cv.create_text(166, 54, text=f"{len(rows)}／{len(KINDS)} 種　每一種留下第一次胡到的那副牌", anchor="w", fill="#c6d6c9", font=(FONT, win.fs(10.5)))
    game_table.button(win, win.W - 160, 32, 116, 38, "回牌桌", win.toggle_book, tone=game_table.GOLD, on=True, size=11.5)
    w, h, gap = 252, 122, 8
    for k, kind in enumerate(KINDS):
        x, y = 44 + k % 4 * (w + gap), 86 + k // 4 * (h + gap)
        row = rows.get(kind.name)
        if row is None:
            game_table.lane(win, x, y, w, h)
            cv.create_text(x + 14, y + 22, text=kind.name, anchor="w", fill="#dfeae2", font=(FONT, win.fs(11.5), "bold"))
            cv.create_text(x + w - 14, y + 22, text=f"{kind.tai} 台", anchor="e", fill="#a9c2b3", font=(FONT, win.fs(10)))
            cv.create_text(x + 14, y + 52, text=kind.how, anchor="nw", fill="#a9c2b3", width=(w - 28) * win.s, font=(FONT, win.fs(9.5)))
            continue
        game_art.draw_panel(win, x, y, w, h)
        cv.create_text(x + 14, y + 20, text=kind.name, anchor="w", fill=_INK, font=(FONT, win.fs(11.5), "bold"))
        cv.create_text(x + w - 14, y + 20, text=f"{kind.tai} 台", anchor="e", fill=_GOLD, font=(FONT, win.fs(10), "bold"))
        _hand(win, x + 14, y + 38, w - 28, row.get("tiles"))
        cv.create_text(x + 14, y + h - 14, text=str(row.get("day", "")).replace("-", "/"), anchor="w", fill=_SOFT, font=(FONT, win.fs(8.5)))
        cv.create_text(x + w - 14, y + h - 14, text=f"胡過 {game_records._int(row.get('n'))} 次", anchor="e", fill=_SOFT, font=(FONT, win.fs(8.5)))


def _hand(win: Any, x: float, y: float, w: float, groups: Any) -> None:
    """那副牌排成兩排；存檔壞掉就不畫。"""
    tiles = [t for group in groups if isinstance(group, list) for t in group if isinstance(t, int) and 0 <= t < 42] if isinstance(groups, list) else []
    per = max(9, (len(tiles) + 1) // 2)
    wide = min(24.0, w / per)
    for k, t in enumerate(tiles[:2 * per]):
        win._tile(x + k % per * wide, y + k // per * 31, t, wide, 29)
