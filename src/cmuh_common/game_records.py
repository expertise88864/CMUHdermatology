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
import os
from datetime import date
from typing import Callable, Optional

from . import game_feats

RESULTS = ("win", "loss", "draw")
GENERIC_FILE = "game_records.json"
# 之後新增的遊戲:id → 顯示名稱(record() 只接受這裡列出的)
GENERIC_GAMES: dict = {"bigtwo": "大老二", "pickred": "撿紅點", "sevens": "牌七", "colorcard": "換色接龍",
                       "dicepoker": "骰子撲克", "slots": "拉霸（每轉一次，有中算勝）",
                       "sudoku": "數獨", "nonogram": "數織", "dinner": "小蟎晚宴", "deduction": "推理晚宴", "hideseek": "捉迷藏（小蟎）",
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


_QUIET = {"hideseek", "slots"}               # 捉迷藏小蟎自己會反應；拉霸每轉都記，中大獎才說


_MET = {"bigtwo": "friends", "mahjong": "mahjong_friends", "checkers": "checkers_friends"}     # 打完一場（一輪、一盤跳棋）：和每位牌友的對戰


def meet(path: str, scores: dict[str, tuple[int, int]], game_id: str = "bigtwo") -> None:
    """一場打完：和每位牌友比總分。`scores` 是 {牌友: (你的分數, 牠的分數)}。"""
    data = _load(path)
    if data is None:
        return
    rows = dict(_d(data.get(_MET[game_id])))
    for name, (mine, theirs) in scores.items():
        row = _d(rows.get(name))
        key = "win" if mine > theirs else "loss" if mine < theirs else "draw"
        rows[name] = {k: _int(row.get(k)) + (k == key) for k in RESULTS} | {"last": [mine, theirs]}
    try:
        from .atomic_io import atomic_write_json
        atomic_write_json(path, data | {_MET[game_id]: rows})
    except Exception:  # noqa: BLE001
        logging.warning("[戰績] 對戰紀錄寫入失敗", exc_info=True)


def met(path: str, game_id: str = "bigtwo") -> dict[str, tuple[int, int]]:
    """和每位牌友：{牌友: (你贏幾場, 你輸幾場)}。"""
    rows = _d((_load(path) or {}).get(_MET[game_id]))
    return {name: (_int(_d(row).get("win")), _int(_d(row).get("loss"))) for name, row in rows.items()}


def lasts(conf_path: Callable[[str], str], friend: str) -> dict[str, str]:
    """和這位牌友玩過的遊戲，上一次是你贏（win）還是牠贏（loss）；沒玩過、平手和舊紀錄都不在裡面。"""
    data = _load(conf_path(GENERIC_FILE)) or {}
    out = {game_id: _d(data.get(game_id)).get("last") for game_id in ("xiangqi", "dicepoker")}
    out["gomoku"] = (_load(conf_path("gomoku_stats.json")) or {}).get("last")
    for game_id, book in _MET.items():
        score = _d(_d(data.get(book)).get(friend)).get("last")
        if isinstance(score, list) and len(score) == 2:
            out[game_id] = "win" if _int(score[0]) > _int(score[1]) else "loss" if _int(score[0]) < _int(score[1]) else ""
    return {game_id: how for game_id, how in out.items() if how in ("win", "loss")}


def record(path: str, game_id: str, result: str) -> bool:
    """新遊戲記一局(result:win / loss / draw)。檔案暫時讀不到時不寫,以免蓋掉紀錄。"""
    if game_id not in GENERIC_GAMES or result not in RESULTS:
        return False
    data = _load(path)
    if data is None:
        logging.warning("[戰績] 紀錄檔暫時讀不到，這局不記")
        return False
    old = _d(data.get(game_id))
    row: dict = {k: _int(old.get(k)) for k in RESULTS + ("streak", "best_streak")}
    row[result] += 1
    row["last"] = result                                    # 上一局誰贏：牌友來作客時會提起
    if result == "win":
        row["streak"] += 1
        row["best_streak"] = max(row["best_streak"], row["streak"])
    elif result == "loss":
        row["streak"] = 0
    data[game_id] = row
    try:
        from .atomic_io import atomic_write_json
        atomic_write_json(path, data)
        if game_id not in _QUIET:                           # 桌面寵物有開就一起慶祝或安慰
            from . import fun_events
            fun_events.emit(game_id, result=result, counted=True, streak=row["streak"])
        return True
    except Exception:  # noqa: BLE001
        logging.warning("[戰績] 寫入失敗", exc_info=True)
        return False


def played(path: str, game_id: str) -> int:
    """這個遊戲記過幾局（頭幾局多說一點怎麼玩；沒選過難度的從簡單開始）。檔案讀不到就當作玩過很多局。"""
    data = _load(path)
    return 999 if data is None else sum(_int(_d(data.get(game_id)).get(k)) for k in RESULTS)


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


MURALS = ("snow", "sea", "garden", "deep", "market", "train", "window", "space")  # 等於 nonogram_pictures.murals() 的代號；從那邊讀要先載入全部的圖
ENDINGS = 84                                        # 等於 romance.engine.ALL_ENDING_COUNT；從那邊讀要載入全部劇本，太慢


def short(conf_path: Callable[[str], str]) -> dict[str, str]:
    """每個遊戲一句話的戰績（沒玩過的不在裡面）。"""
    out: dict[str, str] = {}

    def won(game_id: str, win: int, loss: int, streak: int = 0) -> None:
        if win or loss:
            out[game_id] = f"贏 {win}　輸 {loss}" + (f"　{streak} 連勝" if streak >= 2 else "")

    generic = _load(conf_path(GENERIC_FILE)) or {}
    for game_id in GENERIC_GAMES:
        row = _d(generic.get(game_id))
        if game_id in ("sudoku", "nonogram"):
            if _int(row.get("win")):
                out[game_id] = f"完成 {_int(row.get('win'))} 題"
        elif game_id == "dinner":
            if _int(row.get("win")):
                out[game_id] = f"破了 {_int(row.get('win'))} 件"
        elif game_id == "xiangqi" and not (_int(row.get("win")) or _int(row.get("loss"))):
            solved = len(_d((_load(conf_path(GENERIC_FILE)) or {}).get("xiangqi_book")))
            if solved:
                out[game_id] = f"殘局解開 {solved} 題"
        elif game_id != "slots":
            won(game_id, _int(row.get("win")), _int(row.get("loss")), _int(row.get("streak")))
    mines = _load(conf_path("minesweeper_stats.json")) or {}
    won("minesweeper", _int(mines.get("won")), max(0, _int(mines.get("played")) - _int(mines.get("won"))))
    boards = [_d(row) for row in _d((_load(conf_path("gomoku_stats.json")) or {}).get("vs")).values()]
    won("gomoku", sum(_int(row.get("win")) for row in boards), sum(_int(row.get("loss")) for row in boards),
        max((_int(row.get("streak")) for row in boards), default=0))
    coins = _d(_load(conf_path("slots.json")) or {}).get("coins")
    if coins is not None:
        out["slots"] = f"{_int(coins)} 枚代幣"
    endings = (_load(conf_path("romance_save.json")) or {}).get("endings")
    if isinstance(endings, list) and endings:
        out["romance"] = f"結局 {len({e for e in endings if isinstance(e, str)})}/{ENDINGS}"
    return out


def wins(conf_path: Callable[[str], str]) -> dict[str, int]:
    """每個遊戲贏了幾次；戀愛遊戲是看過幾種結局，`feats` 是換禮物的成就加段位。讀不到的當作 0。"""
    rows = _load(conf_path(GENERIC_FILE)) or {}
    out = {game_id: _int(_d(rows.get(game_id)).get("win")) for game_id in GENERIC_GAMES if game_id != "hideseek"}
    out["minesweeper"] = _int((_load(conf_path("minesweeper_stats.json")) or {}).get("won"))
    boards = _d((_load(conf_path("gomoku_stats.json")) or {}).get("vs")).values()
    out["gomoku"] = sum(_int(_d(row).get("win")) for row in boards)
    endings = (_load(conf_path("romance_save.json")) or {}).get("endings")
    out["romance"] = len({e for e in endings if isinstance(e, str)}) if isinstance(endings, list) else 0
    pics = _d(_d((_load(conf_path("puzzles.json")) or {}).get("nonogram")).get("pics"))
    out |= {f"mural_{key}": int(all(f"{key}{k}" in pics for k in range(6))) for key in MURALS}
    out["feats"] = game_feats.score(len(game_feats.earned(os.path.dirname(conf_path(GENERIC_FILE)))), out)
    return out


def daily_history(conf_path: Callable[[str], str]) -> dict[str, dict[str, float]]:
    """每日一題做完的日子：{遊戲: {日期: 幾秒}}；不計時的、用了提示才做完的是 -1。`game_launcher.DAILY` 的每一個遊戲都要有。"""
    records, puzzles = _load(conf_path(GENERIC_FILE)) or {}, _load(conf_path("puzzles.json")) or {}
    out = {game_id: dict.fromkeys(_d(records.get(f"{game_id}_book")), -1.0) for game_id in ("dinner", "xiangqi")}
    def solved(game_id: str, front: str) -> dict[str, float]:
        puzzle = _d(puzzles.get(game_id))
        return {key[len(front):]: -1.0 for key in _d(puzzle.get("days")) if key.startswith(front)} | _timed(puzzle.get("daily"), front)

    out["sudoku"] = solved("sudoku", "")
    out["nonogram"] = {day: secs for size in (10, 15) for day, secs in solved("nonogram", f"d{size}|").items() if _nonogram_size(day) == size}
    out["minesweeper"] = _timed((_load(conf_path("minesweeper_stats.json")) or {}).get("daily"))
    return out


def _nonogram_size(day: str) -> int:
    from . import daily_plan
    try:
        return daily_plan.nonogram_size(date.fromisoformat(day))
    except ValueError:
        return 0


def _timed(days: object, front: str = "") -> dict[str, float]:
    return {key[len(front):]: float(secs) for key, secs in _d(days).items() if key.startswith(front) and isinstance(secs, (int, float)) and secs > 0}


def dinner_food(conf_path: Callable[[str], str], day: str) -> str:
    """晚宴那一天被偷吃的菜；還沒破案是空字串。"""
    return str(_d(_d((_load(conf_path(GENERIC_FILE)) or {}).get("dinner_book")).get(day)).get("food", ""))


def daily_seconds(conf_path: Callable[[str], str], game_id: str, day: str) -> float:
    """今天的每日一題花了幾秒；還沒完成是 0，完成了但沒有時間的是 -1。"""
    return daily_history(conf_path)[game_id].get(day, 0.0)
