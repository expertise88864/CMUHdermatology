# -*- coding: utf-8 -*-
"""休閒模式「我的戰績」(使用者 2026-12-08:各遊戲分開記幾勝幾負，存在本機)。

- 踩地雷、五子棋照舊用自己的紀錄檔(settings/minesweeper_stats.json、gomoku_stats.json),
  這裡只讀出來彙整;戀愛遊戲顯示結局收集數。
- 之後新增的遊戲統一用 record() 記在 settings/game_records.json:{遊戲 id: {win, loss, draw, streak, best_streak}}
  (連勝:使用者 2026-12-09 勝負演出要顯示;和局不中斷連勝)。
- 全部只存在這台電腦,不上傳、不跟別台同步。
"""
from __future__ import annotations

import logging
from typing import Callable, Optional

RESULTS = ("win", "loss", "draw")
GENERIC_FILE = "game_records.json"
# 之後新增的遊戲:id → 顯示名稱(record() 只接受這裡列出的)
GENERIC_GAMES: dict = {"bigtwo": "大老二", "pickred": "撿紅點", "sevens": "牌七", "colorcard": "換色接龍",
                       "dicepoker": "骰子撲克", "slots": "拉霸（每轉一次，有中算勝）",
                       "sudoku": "數獨", "nonogram": "數織", "deduction": "推理晚宴", "hideseek": "捉迷藏（小蟎）",
                       "xiangqi": "象棋", "checkers": "跳棋",
                       "mahjong": "麻將（每局，胡算勝、放槍或被自摸算負）",
                       "bridge": "橋牌（每副，南北得分多算勝）"}


def _int(v) -> int:
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return 0


def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def _load(path: str) -> Optional[dict]:
    from .atomic_io import safe_load_json_ex
    try:
        data, status = safe_load_json_ex(path, None)
    except Exception:  # noqa: BLE001
        return None
    if status == "error":
        return None
    return data if isinstance(data, dict) else {}


def _row(name: str, win: int, loss: int, draw: int = 0, note: str = "", played: Optional[int] = None) -> dict:
    played = win + loss + draw if played is None else played
    rate = f"{win * 100 / (win + loss + draw):.0f}%" if (win + loss + draw) else "—"
    return {"game": name, "played": played, "win": win, "loss": loss, "draw": draw, "rate": rate, "note": note}


def record(path: str, game_id: str, result: str) -> bool:
    """新遊戲記一局(result:win / loss / draw)。檔案暫時讀不到時不寫,以免蓋掉紀錄。"""
    if game_id not in GENERIC_GAMES or result not in RESULTS:
        return False
    data = _load(path)
    if data is None:
        logging.warning("[戰績] 紀錄檔暫時讀不到，這局不記")
        return False
    old = _d(data.get(game_id))
    row = {k: _int(old.get(k)) for k in RESULTS + ("streak", "best_streak")}
    row[result] += 1
    if result == "win":
        row["streak"] += 1
        row["best_streak"] = max(row["best_streak"], row["streak"])
    elif result == "loss":
        row["streak"] = 0
    data[game_id] = row
    try:
        from .atomic_io import atomic_write_json
        atomic_write_json(path, data)
        return True
    except Exception:  # noqa: BLE001
        logging.warning("[戰績] 寫入失敗", exc_info=True)
        return False


def streak(path: str, game_id: str) -> int:
    """目前的連勝數(讀不到就 0)。"""
    data = _load(path) or {}
    return _int(_d(data.get(game_id)).get("streak"))


def rows(conf_path: Callable[[str], str]) -> list:
    """戰績表的每一列。conf_path("檔名") → 這台電腦 settings 裡的完整路徑。讀不到的遊戲顯示「讀不到」。"""
    out: list = []
    ms = _load(conf_path("minesweeper_stats.json"))
    if ms is None:
        out.append(_row("踩地雷", 0, 0, note="紀錄檔暫時讀不到"))
    else:
        played, won = _int(ms.get("played")), _int(ms.get("won"))
        best = _d(ms.get("best"))
        n_best = sum(1 for v in best.values() if isinstance(v, list) and v)
        days = len(ms.get("daily") or {}) if isinstance(ms.get("daily"), dict) else 0
        note = f"有紀錄的項目 {n_best} 個；每日挑戰完成 {days} 天" if (n_best or days) else ""
        out.append(_row("踩地雷", won, max(0, played - won), note=note))

    gm = _load(conf_path("gomoku_stats.json"))
    if gm is None:
        out.append(_row("五子棋", 0, 0, note="紀錄檔暫時讀不到"))
    else:
        from .gomoku import ai
        vs = _d(gm.get("vs"))
        for level, label in ai.LEVELS.items():
            w = l_ = d = best = 0
            for key, r in vs.items():
                if str(key).split("|")[0] == level and isinstance(r, dict):
                    w, l_, d = w + _int(r.get("win")), l_ + _int(r.get("loss")), d + _int(r.get("draw"))
                    best = max(best, _int(r.get("best_streak")))
            out.append(_row(f"五子棋．電腦{label}", w, l_, d, note=f"最多 {best} 連勝" if best else ""))
        two = _int(gm.get("two_player"))
        out.append(_row("五子棋．兩人對下", 0, 0, played=two, note="只記盤數"))

    rm = _load(conf_path("romance_save.json"))
    if rm is not None:
        from .romance import engine as romance_engine
        raw = rm.get("endings")
        got = {e for e in (raw if isinstance(raw, list) else [])
               if isinstance(e, str) and e in romance_engine.ALL_ENDINGS}
        # 局數不知道(同一個結局只記一次),只顯示結局收集數(外審第 1 輪)
        out.append({"game": "戀愛遊戲《白袍之下》", "played": "—", "win": "—", "loss": "—", "draw": "—",
                    "rate": "—", "note": f"結局收集 {len(got)}/{romance_engine.ALL_ENDING_COUNT}"})

    gen = _load(conf_path(GENERIC_FILE)) or {}
    for game_id, name in GENERIC_GAMES.items():
        g = _d(gen.get(game_id))
        best = _int(g.get("best_streak"))
        out.append(_row(name, _int(g.get("win")), _int(g.get("loss")), _int(g.get("draw")),
                        note=f"最多 {best} 連勝" if best >= 2 else ""))
    return out


def show_dialog(parent, conf_path: Callable[[str], str]) -> None:
    """「我的戰績」視窗:一個遊戲一列,每次打開都重新讀檔。"""
    import tkinter as tk
    from tkinter import ttk
    d = tk.Toplevel(parent)
    d.title("我的戰績")
    d.transient(parent.winfo_toplevel())
    cols = (("game", "遊戲", 190), ("played", "局數", 60), ("win", "勝", 50), ("loss", "負", 50),
            ("draw", "和", 50), ("rate", "勝率", 60), ("note", "備註", 260))
    tree = ttk.Treeview(d, columns=[c for c, _t, _w in cols], show="headings", height=10)
    for c, title, width in cols:
        tree.heading(c, text=title)
        tree.column(c, width=width, anchor="w" if c in ("game", "note") else "center")
    for r in rows(conf_path):
        tree.insert("", "end", values=[r[c] for c, _t, _w in cols])
    tree.pack(fill="both", expand=True, padx=10, pady=(10, 4))
    ttk.Label(d, text="只記在這台電腦。踩地雷用了提示的局也算在勝場（但不進排行榜）；五子棋用了提示的局不算。",
              foreground="gray").pack(anchor="w", padx=10)
    ttk.Button(d, text="關閉", command=d.destroy).pack(pady=8)
