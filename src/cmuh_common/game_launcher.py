"""休閒模式的每個遊戲怎麼開：視窗在哪個模組、紀錄存在哪個檔案。同一個遊戲只開一個視窗，收起來的叫回來。"""
from __future__ import annotations

import logging
from collections.abc import Callable
from importlib import import_module
from typing import Any, NamedTuple

from . import game_feats
from .game_records import ENDINGS, GENERIC_FILE
from .game_saves import FILE as SAVES_FILE


class Game(NamedTuple):
    name: str
    note: str
    window: str                         # 「模組:類別」
    files: dict[str, str]               # 視窗的參數 → settings 裡的檔名
    options: dict[str, str] = {}
    keeps: bool = True                  # 下到一半的進度由 `game_saves` 存


_RECORDS = {"records_path": GENERIC_FILE}
_PUZZLE = _RECORDS | {"store_path": "puzzles.json"}
_CARDS = "cards.ui:CardTableWindow"

GAMES: dict[str, Game] = {
    "bigtwo": Game("大老二", "跟 3 位電腦玩家", _CARDS, _RECORDS, {"game_id": "bigtwo"}),
    "pickred": Game("撿紅點", "跟 3 位電腦玩家", _CARDS, _RECORDS, {"game_id": "pickred"}),
    "sevens": Game("牌七", "跟 3 位電腦玩家", _CARDS, _RECORDS, {"game_id": "sevens"}),
    "colorcard": Game("換色接龍", "跟 3 位電腦玩家", "tablegames.colorcard_ui:ColorCardWindow", _RECORDS),
    "mahjong": Game("麻將", "台灣十六張", "tablegames.mahjong_ui:MahjongWindow", _RECORDS),
    "bridge": Game("橋牌", "電腦當你的同伴", "tablegames.bridge_ui:BridgeWindow", _RECORDS),
    "minesweeper": Game("踩地雷", "六種玩法，可選不用猜", "minesweeper.ui:MinesweeperWindow",
                        {"stats_path": "minesweeper_stats.json"}),
    "gomoku": Game("五子棋", "跟電腦或兩人輪流", "gomoku.ui:GomokuWindow", {"stats_path": "gomoku_stats.json"}),
    "xiangqi": Game("象棋", "跟電腦，四種難度", "tablegames.xiangqi_ui:XiangqiWindow", _RECORDS),
    "checkers": Game("跳棋", "跟一位或兩位電腦", "tablegames.checkers_ui:CheckersWindow", _RECORDS),
    "sudoku": Game("數獨", "每日一題", "tablegames.sudoku_ui:SudokuWindow", _PUZZLE),
    "nonogram": Game("數織", "每日一題", "tablegames.nonogram_ui:NonogramWindow", _PUZZLE),
    "romance": Game("戀愛遊戲", f"白袍之下，{ENDINGS} 種結局", "romance.ui:RomanceWindow",
                    {"save_path": "romance_save.json"}, keeps=False),
    "dinner": Game("小蟎晚宴", "每天一件小案子，不用猜", "tablegames.dinner_ui:DinnerWindow", _RECORDS),
    "deduction": Game("推理晚宴", "跟牌友比誰先猜到", "tablegames.deduction_ui:DeductionWindow", _RECORDS),
    "dicepoker": Game("骰子撲克", "跟電腦比總分", "tablegames.dicepoker_ui:DicePokerWindow", _RECORDS),
    "slots": Game("拉霸", "只用虛擬代幣", "tablegames.slots_ui:SlotsWindow", _RECORDS | {"coins_path": "slots.json"},
                  keeps=False),
}


#: 每天一題的遊戲：畫面上的說明、進度存在哪一格（`game_saves`）
DAILY = {"dinner": ("今天誰偷吃了？", "dinner:daily"), "xiangqi": ("殘局，三步以內將死", "xiangqi:daily"), "sudoku": ("普通難度", "sudoku:daily"), "nonogram": ("10×10", "nonogram:d10"), "minesweeper": ("中級，保證不用猜", "minesweeper:daily")}


class Launcher:
    """`changed`：遊戲收起或關掉時呼叫，讓休閒頁更新「繼續上次」和戰績。"""

    def __init__(self, parent: Any, changed: Callable[[], None] = lambda: None) -> None:
        self._parent, self._changed = parent, changed
        self._windows: dict[str, Any] = {}

    def open(self, game_id: str, slot: str = "", daily: bool = False) -> None:
        """`slot`：接著下這一格的進度；`daily`：今天的每日一題。都沒給就是上次停的地方。"""
        window = self._windows.get(game_id)
        if window is not None and window.exists():
            window.present()
        else:
            window = self._build(game_id)
        if window is not None and daily:
            window.play_daily()
        elif window is not None and slot:
            window.switch_to(slot)

    def _build(self, game_id: str) -> Any:
        from .paths import get_conf_path
        game = GAMES[game_id]
        try:
            module, name = game.window.split(":")
            build = getattr(import_module(f".{module}", __package__), name)
            window = build(self._parent.winfo_toplevel(), **game.options,
                           **{key: get_conf_path(file) for key, file in game.files.items()})
            if game.keeps:
                window.keep_progress(get_conf_path(SAVES_FILE))
            elif hasattr(window, "bookmarks"):
                window.bookmarks = get_conf_path(SAVES_FILE)
            game_feats.watch(window)
            window.win.bind("<Unmap>", lambda e, top=window.win: self._closed(e, top), add="+")
            self._windows[game_id] = window
            return window
        except Exception:  # noqa: BLE001 — 遊戲開不起來不能影響主程式
            logging.warning("[休閒模式] %s 開不起來（不影響其他功能）", game.name, exc_info=True)
            self._windows.pop(game_id, None)
            return None

    def _closed(self, event: Any, top: Any) -> None:
        if event.widget is top:
            self._parent.after_idle(self._changed)
