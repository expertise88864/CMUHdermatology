# -*- coding: utf-8 -*-
"""主程式「休閒模式」分頁(2026-12-04 使用者定案:放在「設定」前面)。

內容:桌面寵物小蟎的開關(從「小工具」分頁搬過來)、小遊戲(踩地雷、五子棋、撲克、棋類、戀愛遊戲)、我的戰績。
主程式只呼叫 build_leisure_tab,把寵物勾選框的變數/回呼和開遊戲的回呼傳進來;
五子棋沒傳回呼時由這裡自己開(視窗掛在分頁所在的主視窗下)。
"""
from __future__ import annotations

import logging
from typing import Callable, Optional


def build_leisure_tab(parent, *, pet_var, on_pet_toggle: Callable[[], None], pet_available: bool,
                      open_minesweeper: Callable[[], None],
                      open_gomoku: Optional[Callable[[], None]] = None) -> None:
    from tkinter import ttk

    ttk.Label(parent, text="休閒模式", font=("Microsoft JhengHei UI", 14, "bold")).pack(anchor="w")
    ttk.Label(parent, text="看診空檔放鬆一下。每台電腦各自設定，不影響其他電腦與門診功能。",
              foreground="gray").pack(anchor="w", pady=(0, 8))

    pet = ttk.LabelFrame(parent, text="桌面寵物小蟎", padding=10)
    pet.pack(fill="x", pady=(0, 10))
    ttk.Checkbutton(pet, text="寵物模式（勾選才會出現）", variable=pet_var, command=on_pet_toggle,
                    state="normal" if pet_available else "disabled").pack(anchor="w", pady=2)
    ttk.Label(pet, text=("會在桌面下緣爬來爬去的像素蠕形蟎。右鍵餵食（每個真的有門診的時段一餐）、"
                         "跳舞、換衣服、看圖鑑；可以拖著甩出去、雙擊轉圈。點牠不會搶走 HIS 的輸入焦點。"),
              foreground="gray", wraplength=620, justify="left").pack(anchor="w", pady=(2, 0))

    games = ttk.LabelFrame(parent, text="小遊戲", padding=10)
    games.pack(fill="x")
    head = ttk.Frame(games)
    head.pack(fill="x", pady=(0, 8))
    ttk.Button(head, text="我的戰績", command=lambda: _show_records(parent), width=12).pack(side="left")
    ttk.Label(head, text="各遊戲分開記幾勝幾負，只存在這台電腦。", foreground="gray").pack(side="left", padx=10)
    row = ttk.Frame(games)
    row.pack(fill="x")
    ttk.Button(row, text="踩地雷", command=open_minesweeper, width=12).pack(side="left")
    ttk.Label(row, text=("初級 9×9、中級 16×16、高級 30×16，也可以自訂（最大 40×24）。\n"
                         "玩法：經典、六角形、雙雷格、騎士、無邊界、每日挑戰；可選「保證不用猜」。"),
              foreground="gray", justify="left").pack(side="left", padx=10)
    row2 = ttk.Frame(games)
    row2.pack(fill="x", pady=(8, 0))
    ttk.Button(row2, text="五子棋", command=open_gomoku or _gomoku_opener(parent), width=12).pack(side="left")
    ttk.Label(row2, text=("和電腦下（簡單／普通／困難）或兩人輪流下；可執黑或執白。\n"
                          "棋盤 15×15 或 19×19；規則：自由（五子以上）或標準（剛好五子）。"),
              foreground="gray", justify="left").pack(side="left", padx=10)
    row_cards = ttk.Frame(games)
    row_cards.pack(fill="x", pady=(8, 0))
    for game_id, name in (("bigtwo", "大老二"), ("pickred", "撿紅點"), ("sevens", "牌七")):
        ttk.Button(row_cards, text=name, command=_cards_opener(parent, game_id), width=8).pack(side="left",
                                                                                           padx=(0, 4))
    ttk.Label(row_cards, text="跟 3 位電腦玩家打牌；規則在牌桌的「規則」按鈕。", foreground="gray").pack(
        side="left", padx=6)
    row_table = ttk.Frame(games)
    row_table.pack(fill="x", pady=(8, 0))
    for game_id, name in (("colorcard", "換色接龍"), ("dicepoker", "骰子撲克"), ("slots", "拉霸")):
        ttk.Button(row_table, text=name, command=_table_opener(parent, game_id), width=8).pack(side="left",
                                                                                            padx=(0, 4))
    ttk.Label(row_table, text="換色接龍跟 3 位電腦玩家；骰子撲克跟電腦比總分；拉霸只用虛擬代幣。",
              foreground="gray").pack(side="left", padx=6)
    row_puzzle = ttk.Frame(games)
    row_puzzle.pack(fill="x", pady=(8, 0))
    for game_id, name in (("sudoku", "數獨"), ("nonogram", "數織"), ("deduction", "推理晚宴")):
        ttk.Button(row_puzzle, text=name, command=_table_opener(parent, game_id), width=8).pack(side="left",
                                                                                             padx=(0, 4))
    ttk.Label(row_puzzle, text="數獨、數織有每日一題（每台電腦同一天同一題）；推理晚宴：誰偷吃了生日蛋糕？",
              foreground="gray").pack(side="left", padx=6)
    row_big = ttk.Frame(games)
    row_big.pack(fill="x", pady=(8, 0))
    for game_id, name in (("xiangqi", "象棋"), ("checkers", "跳棋"), ("mahjong", "麻將"), ("bridge", "橋牌")):
        ttk.Button(row_big, text=name, command=_table_opener(parent, game_id), width=8).pack(side="left",
                                                                                          padx=(0, 4))
    ttk.Label(row_big, text=("象棋、跳棋跟電腦（三種難度；跳棋可一位或兩位電腦）；\n"
                             "麻將是台灣十六張；橋牌你坐南、電腦當同伴（簡化叫牌）。"),
              foreground="gray", justify="left").pack(side="left", padx=6)
    row3 = ttk.Frame(games)
    row3.pack(fill="x", pady=(8, 0))
    ttk.Button(row3, text="戀愛遊戲", command=_romance_opener(parent), width=12).pack(side="left")
    ttk.Label(row3, text=("《白袍之下：皮膚科心動處方》七章、八種結局，可選自己與對方的性別。\n"
                          "每一步自動存檔；Esc 立刻收起視窗，再按一次按鈕就回來。"),
              foreground="gray", justify="left").pack(side="left", padx=10)
    _pictures_row(games)


def _pictures_row(games) -> None:
    """遊戲圖片的下載狀況(romance/assets.py:閒置時背景下載)與「立即下載」。全部到齊就收起這一列。"""
    from tkinter import ttk

    from .romance import assets
    if not assets.missing():
        return
    row = ttk.Frame(games)
    row.pack(fill="x", pady=(8, 0))
    button = ttk.Button(row, text="立即下載圖片", width=12)
    button.pack(side="left")
    label = ttk.Label(row, text="", foreground="gray", justify="left")
    label.pack(side="left", padx=10)

    def now() -> None:
        job = assets.downloader()
        if job is not None:
            job.boost("button")
        show()

    def show() -> None:
        have, total = assets.progress()
        if have >= total:
            row.destroy()
            return
        job = assets.downloader()
        if job is not None and job.resting:
            how = "暫時抓不到（網路），稍後會自動再試"
        elif job is not None and job.boosted:
            how = "下載中…"
        else:
            how = "電腦閒置時會自動在背景下載，不影響看診"
        label.configure(text=f"戀愛遊戲圖片 {have}／{total} 張：{how}。\n還沒下載好也能玩，先用簡化畫面。")

    def tick() -> None:
        try:
            if not row.winfo_exists():
                return
            show()
            if row.winfo_exists():
                row.after(3000, tick)
        except Exception:  # noqa: BLE001 — 視窗關掉了
            logging.debug("[遊戲圖片] 狀態列更新停止", exc_info=True)

    button.configure(command=now)
    tick()


def _gomoku_opener(parent) -> Callable[[], None]:
    """開五子棋視窗;已經開著就叫到前面。戰績存在 settings/gomoku_stats.json。"""
    holder: dict = {}

    def open_window() -> None:
        win = holder.get("win")
        if win is not None and win.exists():
            win.lift()
            return
        try:
            from .gomoku.ui import GomokuWindow
            from .paths import get_conf_path
            holder["win"] = GomokuWindow(parent.winfo_toplevel(), stats_path=get_conf_path("gomoku_stats.json"))
        except Exception:  # noqa: BLE001
            logging.warning("[五子棋] 開啟失敗(不影響其他功能)", exc_info=True)
            holder.pop("win", None)

    return open_window


def _romance_opener(parent) -> Callable[[], None]:
    """開戀愛遊戲;已經開著(或被 Esc 收起來)就叫回前面。存檔在 settings/romance_save.json。"""
    holder: dict = {}

    def open_window() -> None:
        win = holder.get("win")
        if win is not None and win.exists():
            win.present()
            return
        try:
            from .paths import get_conf_path
            from .romance.ui import RomanceWindow
            holder["win"] = RomanceWindow(parent.winfo_toplevel(), save_path=get_conf_path("romance_save.json"))
        except Exception:  # noqa: BLE001
            logging.warning("[戀愛遊戲] 開啟失敗(不影響其他功能)", exc_info=True)
            holder.pop("win", None)

    return open_window


def _show_records(parent) -> None:
    try:
        from .game_records import show_dialog
        from .paths import get_conf_path
        show_dialog(parent, get_conf_path)
    except Exception:  # noqa: BLE001
        logging.warning("[戰績] 開啟失敗(不影響其他功能)", exc_info=True)


def _cards_opener(parent, game_id: str) -> Callable[[], None]:
    """開撲克牌桌(大老二/撿紅點/牌七);同一種已經開著就叫到前面。戰績記在 settings/game_records.json。"""
    holder: dict = {}

    def open_window() -> None:
        win = holder.get("win")
        if win is not None and win.exists():
            win.present()
            return
        try:
            from .cards.ui import CardTableWindow
            from .game_records import GENERIC_FILE
            from .paths import get_conf_path
            holder["win"] = CardTableWindow(parent.winfo_toplevel(), game_id=game_id,
                                            records_path=get_conf_path(GENERIC_FILE))
        except Exception:  # noqa: BLE001
            logging.warning("[撲克] 開啟失敗(不影響其他功能)", exc_info=True)
            holder.pop("win", None)

    return open_window


def _table_opener(parent, game_id: str) -> Callable[[], None]:
    """開換色接龍/骰子撲克/拉霸/數獨/數織/推理晚宴/象棋/跳棋/麻將/橋牌;已經開著就叫到前面。
    戰績記在 settings/game_records.json。"""
    holder: dict = {}

    def open_window() -> None:
        win = holder.get("win")
        if win is not None and win.exists():
            win.present()
            return
        try:
            from .game_records import GENERIC_FILE
            from .paths import get_conf_path
            top, rec = parent.winfo_toplevel(), get_conf_path(GENERIC_FILE)
            if game_id == "colorcard":
                from .tablegames.colorcard_ui import ColorCardWindow
                holder["win"] = ColorCardWindow(top, records_path=rec)
            elif game_id in ("sudoku", "nonogram"):
                if game_id == "sudoku":
                    from .tablegames.sudoku_ui import SudokuWindow as PuzzleWindow
                else:
                    from .tablegames.nonogram_ui import NonogramWindow as PuzzleWindow
                holder["win"] = PuzzleWindow(top, records_path=rec, store_path=get_conf_path("puzzles.json"))
            elif game_id == "xiangqi":
                from .tablegames.xiangqi_ui import XiangqiWindow
                holder["win"] = XiangqiWindow(top, records_path=rec)
            elif game_id == "checkers":
                from .tablegames.checkers_ui import CheckersWindow
                holder["win"] = CheckersWindow(top, records_path=rec)
            elif game_id == "bridge":
                from .tablegames.bridge_ui import BridgeWindow
                holder["win"] = BridgeWindow(top, records_path=rec)
            elif game_id == "mahjong":
                from .tablegames.mahjong_ui import MahjongWindow
                holder["win"] = MahjongWindow(top, records_path=rec)
            elif game_id == "deduction":
                from .tablegames.deduction_ui import DeductionWindow
                holder["win"] = DeductionWindow(top, records_path=rec)
            elif game_id == "dicepoker":
                from .tablegames.dicepoker_ui import DicePokerWindow
                holder["win"] = DicePokerWindow(top, records_path=rec)
            else:
                from .tablegames.slots_ui import SlotsWindow
                holder["win"] = SlotsWindow(top, records_path=rec, coins_path=get_conf_path("slots.json"))
        except Exception:  # noqa: BLE001
            logging.warning("[桌上遊戲] 開啟失敗(不影響其他功能)", exc_info=True)
            holder.pop("win", None)

    return open_window
