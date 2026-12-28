"""小遊戲的成就：每個遊戲兩、三個，達成的日期記在 settings/game_feats.json（使用者 2026-12-24）。

一局結束時遊戲視窗呼叫 `settle(視窗, 結果)`，條件直接看視窗和這一局的引擎。

段位（使用者 2026-12-27）：同一個遊戲贏得越多段越高，從戰績算，不另外存。小蟎的衣服和家具看「成就數＋最熟的兩個遊戲的段數」，
所以只玩兩個遊戲也拿得到全部的禮物；只多不少，已經拿到的不會不見。
"""
from __future__ import annotations

import logging
import os
from collections.abc import Callable
from datetime import date
from typing import Any, NamedTuple

FILE = "game_feats.json"
#: 成就加段位到幾 → 小蟎得到什麼（衣服在 desk_pet.catalog，家具在 desk_pet.furniture）
GIFTS = {"medals": (5, "獎牌牆"), "laurel": (10, "桂冠"), "arcade": (16, "大型電玩"), "champion": (24, "冠軍外套")}

#: 一段到十二段要贏幾次，後面每一段一樣多。四個人打的四次才贏一次，要的次數少一半；換色接龍和拉霸沒有段位
FOUR_PLAYERS = ("bigtwo", "pickred", "sevens", "mahjong", "deduction")
_FEW = (1, 3, 6, 10, 15, 20, 25, 30, 35, 40, 45, 50)
_MANY = tuple(need * 2 for need in _FEW)
_NO_DAN = ("colorcard", "slots", "romance")
DAN_NAMES = ("", "一段", "二段", "三段", "四段", "五段", "六段", "七段", "八段", "九段", "十段", "十一段", "十二段")
BEST_GAMES = 2

Test = Callable[[Any, str], bool]


class Feat(NamedTuple):
    id: str
    game: str
    name: str
    how: str
    test: Test                                      # (遊戲視窗, 這一局的結果) → 達成了嗎


def _won(_window: Any, result: str) -> bool:
    return result == "win"


def _beat(*levels: str) -> Test:
    return lambda w, result: result == "win" and w.level in levels


def _when(test: Callable[[Any], bool]) -> Test:
    return lambda w, result: result == "win" and test(w)


def _bridge(level: int) -> Test:
    def test(w: Any, _result: str) -> bool:
        g = w.game
        return g.contract is not None and g.declarer is not None and g.declarer % 2 == 0 and g.score()[2] and g.contract[0] >= level
    return test


def _triple(w: Any, _result: str) -> bool:
    return len(set(w.machine.reels)) == 1


def _came_back(w: Any) -> bool:
    """大老二三局一場：第三局開始前只有你墊底，最後總分最高。"""
    match = getattr(w, "match", None)
    return match is not None and match.over and match.result() == "win" and match.before[0] < min(match.before[1:])


FEATS = (
    Feat("bigtwo_win", "bigtwo", "先走一步", "贏一局", _won),
    Feat("bigtwo_shut", "bigtwo", "關門", "贏的時候，有一家還剩 10 張以上", _when(lambda w: max(map(len, w.game.hands)) >= 10)),
    Feat("bigtwo_hard", "bigtwo", "牌桌老手", "贏過「困難」", _beat("hard")),
    Feat("bigtwo_turn", "bigtwo", "逆轉", "三局一場，第三局開始前墊底，最後贏了", lambda w, _r: _came_back(w)),
    Feat("bigtwo_fold", "bigtwo", "見好就收", "靠收手少扣 10 分以上", lambda w, _r: getattr(getattr(w, "match", None), "saved", 0) >= 10),
    Feat("pickred_win", "pickred", "開張大吉", "贏一局", _won),
    Feat("pickred_90", "pickred", "滿江紅", "一局拿到 90 分", _when(lambda w: w.game.score(0) >= 90)),
    Feat("sevens_win", "sevens", "接龍高手", "贏一局", _won),
    Feat("sevens_clean", "sevens", "一張不蓋", "整局沒有蓋牌", _when(lambda w: not w.game.covered[0])),
    Feat("colorcard_win", "colorcard", "出清", "贏一局", _won),
    Feat("colorcard_action", "colorcard", "漂亮收尾", "最後一張用功能牌或換色牌贏", _when(lambda w: not w.game.top.face.isdigit())),
    Feat("colorcard_far", "colorcard", "遙遙領先", "贏的時候，另外三家一共還有 20 張以上", _when(lambda w: sum(map(len, w.game.hands)) >= 20)),
    Feat("mahjong_win", "mahjong", "胡了", "胡一次", _won),
    Feat("mahjong_self", "mahjong", "自己來", "自摸一次", _when(lambda w: w.game.self_drawn)),
    Feat("mahjong_five", "mahjong", "大牌", "一次胡 5 台以上", _when(lambda w: sum(n for _name, n in w.game.result_tai) >= 5)),
    Feat("mahjong_first", "mahjong", "一輪第一", "四局打完，總分最高", lambda w, _result: w.round.over and w.round.result() == "win"),
    Feat("mahjong_book", "mahjong", "會胡的人", "胡牌收藏有 10 種", _when(lambda w: w.collected >= 10)),
    Feat("bridge_made", "bridge", "說到做到", "你這一邊做成合約", _bridge(1)),
    Feat("bridge_slam", "bridge", "滿貫", "做成 6 線以上的合約", _bridge(6)),
    Feat("minesweeper_win", "minesweeper", "全身而退", "完成一局，不用提示", _when(lambda w: not w.hinted)),
    Feat("minesweeper_expert", "minesweeper", "拆彈專家", "完成高級，不用提示", _when(lambda w: not w.hinted and w.diff_id == "expert" and not w.daily_day)),
    Feat("gomoku_win", "gomoku", "五子連珠", "贏過電腦", _beat("easy", "normal", "hard")),
    Feat("gomoku_white", "gomoku", "後發先至", "執白贏過「普通」或「困難」", _when(lambda w: w.human == 2 and w.level in ("normal", "hard"))),
    Feat("gomoku_hard", "gomoku", "棋高一著", "贏過「困難」", _beat("hard")),
    Feat("xiangqi_win", "xiangqi", "將軍", "贏過電腦", _won),
    Feat("xiangqi_normal", "xiangqi", "運籌帷幄", "贏過「普通」以上", _beat("normal", "hard", "best")),
    Feat("xiangqi_hard", "xiangqi", "楚河霸主", "贏過「困難」以上", _beat("hard", "best")),
    Feat("xiangqi_end", "xiangqi", "步步進逼", "解開一題三步的殘局，不用提示", lambda w, r: r == "solved" and w.game.puzzle.steps == 3 and not w.endgame.hints),
    Feat("xiangqi_ways", "xiangqi", "殺法收藏", "每日殘局用過 5 種有名字的殺法", lambda w, r: r == "solved" and len(w.endgame.ways()) >= 5),
    Feat("checkers_win", "checkers", "全員到家", "贏一局", _won),
    Feat("checkers_three", "checkers", "以一敵二", "贏過兩位電腦", _when(lambda w: w.n_players == 3)),
    Feat("checkers_hard", "checkers", "跳躍大師", "贏過「普通」以上，不用提示", _when(lambda w: w.level in ("normal", "hard") and not w.hinted)),
    Feat("sudoku_win", "sudoku", "數字有序", "完成一題，不用提示", _when(lambda w: not w.game.hinted)),
    Feat("sudoku_hard", "sudoku", "燒腦", "完成「困難」，不用提示", _when(lambda w: w.level == "hard" and not w.game.hinted)),
    Feat("nonogram_win", "nonogram", "看出來了", "完成一題，不用提示", _when(lambda w: not w.game.hinted)),
    Feat("nonogram_big", "nonogram", "大畫家", "完成 15×15，不用提示", _when(lambda w: w.game.w == 15 and not w.game.hinted)),
    Feat("nonogram_mural", "nonogram", "壁畫家", "拼好一張大圖", _when(lambda w: w.mural is not None and not w.mural.missing(w.store.pictures("nonogram")))),
    Feat("dinner_first", "dinner", "第一件案子", "小蟎晚宴破案一次", _won),
    Feat("dinner_hard", "dinner", "都是真話", "「傷腦筋」破案，不用提示", _when(lambda w: w.level == "hard" and not w.hints)),
    Feat("deduction_win", "deduction", "真相大白", "破案一次", _won),
    Feat("deduction_fast", "deduction", "神探", "紀錄不到 13 條就破案", _when(lambda w: len(w.game.log) < 13)),
    Feat("dicepoker_win", "dicepoker", "手氣不錯", "贏一局", _won),
    Feat("dicepoker_five", "dicepoker", "五顆一樣", "填到「五同」50 分", lambda w, _r: w.game.me.sheet.filled.get("five") == 50),
    Feat("dicepoker_250", "dicepoker", "高分", "一局 250 分以上", lambda w, _r: w.game.me.sheet.total() >= 250),
    Feat("slots_triple", "slots", "三個一樣", "轉出三個相同的圖", _triple),
    Feat("slots_big", "slots", "大獎", "一次中押注的 10 倍以上", _when(lambda w: (w.last_win or 0) >= w.bet * w.BIG_WIN)),
)


def _load(folder: str) -> dict[str, str] | None:
    """{成就: 哪一天}；檔案暫時讀不到是 None（這時不能寫，以免蓋掉）。"""
    from .atomic_io import safe_load_json_ex
    try:
        data, status = safe_load_json_ex(os.path.join(folder, FILE), None)
    except Exception:  # noqa: BLE001
        return None
    if status == "error":
        return None
    known = {feat.id for feat in FEATS}
    return {k: v for k, v in data.items() if k in known and isinstance(v, str) and len(v) == 10} if isinstance(data, dict) else {}


def earned(folder: str) -> dict[str, str]:
    """達成了哪些、哪一天。"""
    return _load(folder) or {}


def steps(game_id: str) -> tuple[int, ...]:
    """這個遊戲每一段要贏幾次；沒有段位的是空的。"""
    return () if game_id in _NO_DAN else _FEW if game_id in FOUR_PLAYERS else _MANY


def dan(game_id: str, wins: int) -> int:
    """贏了這麼多次是幾段，0 是還沒有。"""
    return sum(wins >= need for need in steps(game_id))


def score(earned_count: int, wins: dict[str, int]) -> int:
    """換禮物用的數字：成就數，加上段位最高的兩個遊戲。"""
    return earned_count + sum(sorted((dan(game_id, count) for game_id, count in wins.items()), reverse=True)[:BEST_GAMES])


def _dan_now(window: Any) -> int:
    from . import game_records
    folder = os.path.dirname(os.path.abspath(getattr(window, "records_path", "") or window.stats_path))
    return dan(window.game_id, game_records.wins(lambda name: os.path.join(folder, name)).get(window.game_id, 0))


def watch(window: Any) -> None:
    """開視窗時記下現在幾段，之後才知道有沒有升段。"""
    try:
        window.dan_seen = _dan_now(window) if steps(window.game_id) else None
    except Exception:  # noqa: BLE001
        logging.debug("[小遊戲] 段位讀不到", exc_info=True)


def risen(window: Any) -> str:
    """戰績記好之後：剛升段就回傳「大老二三段」，同一段只說一次。"""
    seen = getattr(window, "dan_seen", None)
    if seen is None:
        return ""
    try:
        now = _dan_now(window)
        window.dan_seen = max(now, seen)
        if now <= seen:
            return ""
        from .game_launcher import GAMES
        return f"{GAMES[window.game_id].name}{DAN_NAMES[now]}"
    except Exception:  # noqa: BLE001 — 段位壞掉不能影響結果卡
        logging.debug("[小遊戲] 段位算不出來", exc_info=True)
        return ""


def settle(window: Any, result: str) -> list[str]:
    """這一局新達成的成就，回傳要放在結果畫面上的字。"""
    try:
        folder = os.path.dirname(os.path.abspath(getattr(window, "records_path", "") or window.stats_path))
        have = _load(folder)
        if have is None:
            return []
        new = [feat for feat in FEATS if feat.game == window.game_id and feat.id not in have and feat.test(window, result)]
        if new:
            from .atomic_io import atomic_write_json
            atomic_write_json(os.path.join(folder, FILE), have | {feat.id: date.today().isoformat() for feat in new})
        return [f"成就：{feat.name}" for feat in new]
    except Exception:  # noqa: BLE001 — 成就壞掉不能影響遊戲
        logging.warning("[小遊戲] 成就算不出來", exc_info=True)
        return []
