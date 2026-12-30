"""休閒模式的每個遊戲怎麼開：視窗在哪個模組、紀錄存在哪個檔案。同一個遊戲只開一個視窗，收起來的叫回來。"""
from __future__ import annotations

import logging
from collections.abc import Callable
from importlib import import_module
from typing import Any, NamedTuple

from . import game_feats, glyph_warmup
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


#: 每天一題的遊戲；當天的說明和進度存在哪一格看 `daily_plan.cards`
DAILY = ("dinner", "xiangqi", "sudoku", "nonogram", "minesweeper")


GLYPHS = "cache_game_glyphs.json"        # 開過的遊戲用到哪些字，合成一份，不分遊戲
_GLYPHS_MS = 1500                       # 打開後等畫面都出來再看用了哪些字
_SPARE_MS = 10 * 60_000                 # 收起來這麼久，先把圖放掉；再打開時重畫


class Launcher:
    """`changed`：遊戲收起或關掉時呼叫，讓休閒頁更新「繼續上次」和戰績。"""

    def __init__(self, parent: Any, changed: Callable[[], None] = lambda: None) -> None:
        self._parent, self._changed = parent, changed
        self._windows: dict[str, Any] = {}
        self._spare: dict[str, str] = {}                # 收起來的遊戲 → 等著放掉圖的計時
        self._letters: glyph_warmup.Letters | None = None

    def get_ready(self) -> None:
        """休閒頁打開時叫一次：在背景請 Windows 先畫好上次遊戲用到的字，點遊戲時少等 0.2～0.4 秒。"""
        from .paths import get_conf_path
        if self._letters is None:
            self._letters = glyph_warmup.Letters(get_conf_path(GLYPHS))
            glyph_warmup.start(self._letters, "", False, rest=.002)

    def _learn(self, window: Any) -> None:
        if self._letters is None or not window.exists():
            return
        try:
            self._letters.keep("games", glyph_warmup.together(self._letters.pages.get("games", {}), glyph_warmup.seen(window.win)))
        except Exception:  # noqa: BLE001 — 只是為了下次快一點
            logging.debug("[休閒模式] 沒記到用了哪些字", exc_info=True)

    def open(self, game_id: str, slot: str = "", daily: bool = False) -> None:
        """`slot`：接著下這一格的進度；`daily`：今天的每日一題。都沒給就是上次停的地方。"""
        window = self._windows.get(game_id)
        if window is not None and window.exists():
            self._wake(game_id, window)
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
            window.win.bind("<Unmap>", lambda e, top=window.win: self._closed(e, top, game_id), add="+")
            window.win.bind("<Map>", lambda e, top=window.win: self._wake(game_id, window) if e.widget is top else None, add="+")
            window.win.bind("<Destroy>", lambda e, top=window.win: self._gone(e, top, game_id), add="+")
            self._windows[game_id] = window
            self._parent.after(_GLYPHS_MS, lambda: self._learn(window))
            return window
        except Exception:  # noqa: BLE001 — 遊戲開不起來不能影響主程式
            logging.warning("[休閒模式] %s 開不起來（不影響其他功能）", game.name, exc_info=True)
            self._windows.pop(game_id, None)
            return None

    def _closed(self, event: Any, top: Any, game_id: str) -> None:
        if event.widget is top:
            self._parent.after_idle(self._changed)
            if game_id not in self._spare and game_id in self._windows:
                self._spare[game_id] = self._parent.after(_SPARE_MS, lambda: self._let_go(game_id))

    # ── 不用的圖不佔記憶體 ──
    def _gone(self, event: Any, top: Any, game_id: str) -> None:
        """視窗關掉了：不留著它。"""
        if event.widget is not top:
            return
        self._cancel_spare(game_id)
        if (window := self._windows.get(game_id)) is not None and window.win is top:
            self._windows = {name: other for name, other in self._windows.items() if name != game_id}      # 換新的：可能有人正在一個一個看
            self._forget_shared()

    def _cancel_spare(self, game_id: str) -> None:
        if job := self._spare.pop(game_id, ""):
            try:
                self._parent.after_cancel(job)
            except Exception:  # noqa: BLE001 — 主程式正在關
                logging.debug("[休閒模式] 計時已經不在了", exc_info=True)

    def _let_go(self, game_id: str) -> None:
        self._spare.pop(game_id, None)
        window = self._windows.get(game_id)
        if window is None or not window.exists() or window.win.winfo_ismapped():
            return
        try:
            window.let_go()
        except Exception:  # noqa: BLE001 — 放不掉就照舊留著
            logging.warning("[休閒模式] %s 的圖放不掉", GAMES[game_id].name, exc_info=True)
        self._forget_shared()

    def _forget_shared(self) -> None:
        """大家共用的圖：還有遊戲開在畫面上就先留著。"""
        from . import cardart
        if not any(window.exists() and window.win.winfo_ismapped() for window in self._windows.values()):
            cardart._cache.clear()

    def _wake(self, game_id: str, window: Any) -> None:
        self._cancel_spare(game_id)
        window.wake()
