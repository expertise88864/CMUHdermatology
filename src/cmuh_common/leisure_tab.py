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

    from .ui_layout import ScrollArea, card, px, row, section

    area = ScrollArea(parent, 1020)
    area.pack(fill="both", expand=True)
    page = area.body
    section(page, "桌面寵物小蟎", first=True)
    ttk.Checkbutton(
        row(card(page), "寵物模式", "在桌面下緣爬來爬去，不會搶走 HIS 的輸入焦點。按右鍵可以餵食、換衣服、看圖鑑。"),
        style="Switch.TCheckbutton", variable=pet_var, command=on_pet_toggle,
        state="normal" if pet_available else "disabled").pack()

    head = ttk.Frame(page)
    head.pack(fill="x", pady=(px(page, 26), px(page, 8)))
    ttk.Button(head, text="我的戰績", command=lambda: _show_records(parent)).pack(side="right")
    ttk.Label(head, text="小遊戲", style="Heading.TLabel", padding=0).pack(side="left")
    ttk.Label(head, text="看診空檔放鬆一下，戰績只存在這台電腦。", style="Note.TLabel", padding=0).pack(side="left", padx=10)

    def table(game_id: str) -> Callable[[], None]:
        return _table_opener(parent, game_id)

    def cards(game_id: str) -> Callable[[], None]:
        return _cards_opener(parent, game_id)

    groups: tuple = (
        ("牌類", (("大老二", "跟 3 位電腦玩家", cards("bigtwo")), ("撿紅點", "跟 3 位電腦玩家", cards("pickred")),
                 ("牌七", "跟 3 位電腦玩家", cards("sevens")), ("換色接龍", "跟 3 位電腦玩家", table("colorcard")),
                 ("麻將", "台灣十六張", table("mahjong")), ("橋牌", "電腦當你的同伴", table("bridge")))),
        ("棋類與益智", (("踩地雷", "六種玩法，可選不用猜", open_minesweeper),
                    ("五子棋", "跟電腦或兩人輪流", open_gomoku or _gomoku_opener(parent)),
                    ("象棋", "跟電腦，三種難度", table("xiangqi")), ("跳棋", "跟一位或兩位電腦", table("checkers")),
                    ("數獨", "每日一題", table("sudoku")), ("數織", "每日一題", table("nonogram")))),
        ("故事與運氣", (("戀愛遊戲", "白袍之下，八種結局", _romance_opener(parent)),
                    ("推理晚宴", "誰偷吃了生日蛋糕？", table("deduction")),
                    ("骰子撲克", "跟電腦比總分", table("dicepoker")), ("拉霸", "只用虛擬代幣", table("slots")))),
    )
    grid = ttk.Frame(page)
    grid.pack(fill="x")
    for column, (title, games) in enumerate(groups):
        grid.columnconfigure(column, weight=1, uniform="games")
        box = ttk.Frame(grid, style="Card.TFrame", padding=px(page, 14))
        box.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else px(page, 12), 0))
        box.columnconfigure(1, weight=1)
        ttk.Label(box, text=title, style="Note.TLabel", padding=0).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        for line, (name, note, command) in enumerate(games, 1):
            ttk.Button(box, text=name, command=command, width=8).grid(row=line, column=0, pady=4)
            ttk.Label(box, text=note, style="Note.TLabel", padding=0).grid(row=line, column=1, sticky="w", padx=(10, 0))
    _pictures_row(page)
    area.follow_wheel()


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
    label = ttk.Label(row, text="", style="Note.TLabel", justify="left")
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
        if job is not None and job.stuck:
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
