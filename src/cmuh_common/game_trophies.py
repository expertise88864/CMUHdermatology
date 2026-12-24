"""「戰績與成就」視窗：每個遊戲的勝負，和達成了哪些成就（使用者 2026-12-24）。"""
from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from . import game_feats, game_records, ui_layout
from . import ui_theme as theme
from .game_launcher import GAMES

_WIDTH, _HEIGHT = 1080, 820


def _summary(name: str, rows: list[dict[str, Any]]) -> str:
    """同一個遊戲的幾列（五子棋分難度）合成一句話。"""
    mine = [row for row in rows if row["game"].startswith(name)]
    if not mine:
        return ""
    if isinstance(mine[0]["win"], str):                                 # 戀愛遊戲只有結局收集數
        return str(mine[0]["note"])
    win, loss, draw = (sum(row[key] for row in mine) for key in ("win", "loss", "draw"))
    if not win + loss + draw:
        return "還沒玩過"
    if name in ("數獨", "數織"):
        return f"完成 {win} 題"
    text = f"{win} 勝 {loss} 負" + (f" {draw} 和" if draw else "") + f"　勝率 {win * 100 // (win + loss + draw)}%"
    notes = [row["note"] for row in mine if row["note"] and row["note"] != "只記盤數"]
    return text + (f"　{notes[-1]}" if notes else "")


def _progress(have: int) -> str:
    left = [(need, name) for need, name in game_feats.GIFTS.values() if need > have]
    if not left:
        return "成就的禮物都拿到了。"
    need, name = min(left)
    return f"再 {need - have} 個，小蟎會得到「{name}」。"


class TrophyWindow:
    def __init__(self, parent: tk.Misc, conf_path: Callable[[str], str]) -> None:
        self.win = window = tk.Toplevel(parent)
        window.withdraw()
        window.title("戰績與成就")
        window.transient(parent.winfo_toplevel())
        window.configure(bg=theme.SURFACE)
        window.bind("<Escape>", lambda _e: window.destroy())
        fonts = self._fonts = theme.Fonts(window)
        rows = game_records.rows(conf_path)
        have = game_feats.earned(os.path.dirname(conf_path(game_feats.FILE)))
        frame = ttk.Frame(window, padding=(fonts.px(24), fonts.px(18), fonts.px(8), fonts.px(12)))
        frame.pack(fill="both", expand=True)
        head = ttk.Frame(frame)
        head.pack(fill="x", pady=(0, fonts.px(12)))
        self._label(head, f"成就 {len(have)} / {len(game_feats.FEATS)}", 20, bold=True).pack(side="left")
        self._label(head, _progress(len(have)), 13, quiet=True).pack(side="left", padx=fonts.px(14))
        area = ui_layout.ScrollArea(frame, widest=1200)
        area.pack(fill="both", expand=True)
        columns = ui_layout.Columns(area.body, least=430, gap=40)
        columns.pack(fill="x", padx=(0, fonts.px(16)))
        halves = columns.add(), columns.add()
        lines = [0, 0]                                                   # 兩欄差不多長
        for game_id, game in GAMES.items():
            feats = [feat for feat in game_feats.FEATS if feat.game == game_id]
            side = int(lines[1] < lines[0])
            lines[side] += len(feats) + 2
            self._game(halves[side], game.name, _summary(game.name, rows), feats, have)
        self._label(area.body, "都只記在這台電腦。用了提示的踩地雷、五子棋、象棋和跳棋不列入成就。", 12, quiet=True).pack(anchor="w", pady=fonts.px(16))
        area.follow_wheel()
        ui_layout.open_window(window, _WIDTH, _HEIGHT, (560, 420))
        window.deiconify()
        window.focus_set()

    def _label(self, parent: tk.Misc, text: str, size: float, bold: bool = False, quiet: bool = False) -> ttk.Label:
        return ttk.Label(parent, text=text, font=self._fonts.get(size, bold=bold), padding=0, foreground=theme.MUTED if quiet else theme.INK)

    def _game(self, parent: ttk.Frame, name: str, summary: str, feats: list[game_feats.Feat], have: dict[str, str]) -> None:
        px = self._fonts.px
        head = ttk.Frame(parent)
        head.pack(fill="x", pady=(px(14), px(4)))
        self._label(head, name, 15, bold=True).pack(side="left")
        self._label(head, summary, 12.5, quiet=True).pack(side="left", padx=px(12))
        tk.Frame(parent, background=theme.HAIRLINE, height=1).pack(fill="x", pady=(0, px(4)))
        for feat in feats:
            day = have.get(feat.id, "")
            line = ttk.Frame(parent)
            line.pack(fill="x", pady=px(2))
            ttk.Label(line, text="●" if day else "○", font=self._fonts.get(11), padding=0, foreground=theme.GOOD if day else theme.MUTED).pack(
                side="left", padx=(0, px(8)))
            self._label(line, feat.name, 13.5, bold=bool(day), quiet=not day).pack(side="left")
            self._label(line, feat.how, 12.5, quiet=True).pack(side="left", padx=px(10))
            if day:
                self._label(line, f"{int(day[5:7])}/{int(day[8:10])}", 12.5, quiet=True).pack(side="right")
