"""踩地雷右邊的面板：剩幾顆、小蟎的臉、用時，下面是玩法和盤面的選項（使用者 2026-12-26：和其他遊戲同一套）。

自己一張畫布。盤面用的是實際像素、只改動有變的格子；這裡用基準座標整張重畫，計時只換文字。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from tkinter.font import Font
from types import SimpleNamespace
from typing import Any

from .. import cardart, game_art, game_table
from .. import ui_theme as theme
from . import engine, records

FONT = game_table.FONT
W, H = 304, 640
_LEFT, _WIDE = 4, 284
_FACE = (_LEFT + _WIDE / 2 - 36, 22, _LEFT + _WIDE / 2 + 36, 74)


def lines(widget: tk.Misc, text: str, font: tuple, room: float) -> str:
    """照寬度斷行；句號、逗號、右括號不放在一行的開頭。"""
    measure = Font(widget, font=font).measure
    out = [""]
    for letter in text:
        if measure(out[-1] + letter) > room and letter not in "，。、：；」）":
            out.append("")
        out[-1] += letter
    return "\n".join(line.strip() for line in out)


class Panel:
    """`game`：踩地雷視窗。屬性名稱照 `game_table` 要的（cv、s、ox、oy、kd、hits、hover、fx、fs）。"""

    def __init__(self, game: Any) -> None:
        self.game, self.win, self.kd = game, game.win, game.kd
        self.s, self.ox, self.oy = self.kd, 0.0, 0.0
        self.cv = tk.Canvas(game.win, width=round(W * self.kd), height=round(H * self.kd), highlightthickness=0, bd=0)
        self.hits: list = []
        self.fx = SimpleNamespace(active=False)
        self.hover = game_table.Hover(self)
        self.mines, self.secs = "000", "000"
        self._face: Any = None
        self.custom = ttk.Frame(self.cv)
        for label, var, low, high in (("寬", game.cw, engine.MIN_W, engine.MAX_W), ("高", game.ch, engine.MIN_H, engine.MAX_H), ("雷", game.cm, 1, 800)):
            ttk.Label(self.custom, text=label).pack(side="left")
            box = ttk.Spinbox(self.custom, from_=low, to=high, textvariable=var, width=3)
            box.pack(side="left", padx=(2, 3))
            box.bind("<Return>", lambda _e: game.new_game())
        self.cv.bind("<Button-1>", self._click)

    # ── game_table 用的 ──
    def fs(self, pt: float) -> int:
        return max(6, round(pt * self.s / self.kd))

    def hit(self, x1: float, y1: float, x2: float, y2: float, command: Any) -> None:
        self.hits.append((x1, y1, x2, y2, command))

    def _click(self, event: Any) -> None:
        self.click_at((event.x - self.ox) / self.s, (event.y - self.oy) / self.s)

    def click_at(self, x: float, y: float) -> None:
        for x1, y1, x2, y2, command in reversed(self.hits):
            if x1 <= x <= x2 and y1 <= y <= y2:
                command()
                return

    # ── 大小 ──
    def fit(self, width: int, height: int) -> None:
        """視窗多大，面板就多大：高的視窗放大一點，窄的視窗不要擠掉棋盤。"""
        s = max(.5, min(height / H, width * .36 / W, self.kd * 1.6))
        if abs(s - self.s) > .01:
            self.s = s
            self.cv.configure(width=round(W * s))
            self.render()

    # ── 只換文字或臉 ──
    def show_mines(self, text: str) -> None:
        self.mines = text
        self.cv.itemconfigure("mines", text=text)

    def show_secs(self, text: str) -> None:
        self.secs = text
        self.cv.itemconfigure("secs", text=text)

    def show_face(self, image: Any) -> None:
        self._face = image
        self.cv.itemconfigure("face", image=image)

    # ── 畫面 ──
    def render(self) -> None:
        cv, g = self.cv, self.game
        cv.delete("all")
        self.hits = []
        self.hover.clear()
        cardart._photos(self).new_frame()
        cv.configure(bg=g.ground)
        daily = g.mode_id == g.DAILY
        self._status()
        self._row(104, "玩法", {**{m.id: m.name for m in engine.MODES}, g.DAILY: "每日挑戰"}, g.mode_id, g.set_mode, across=3)
        level = engine.size_id(g.board.mode.id, g.board.w, g.board.h, g.board.mines) if daily else g.diff_id
        self._row(224, "大小", {**{d[0]: d[1] for d in engine.DIFFICULTIES}, "custom": "自訂"}, level, None if daily else g.set_size)
        if level == "custom" and not daily:
            game_table.put_on(self.custom, g.paper)
            cv.create_window(_LEFT, 296, window=self.custom, anchor="w")
            game_table.button(self, _LEFT + _WIDE - 46, 281, 46, 30, "套用", g.new_game, tone=game_table.BLUE)
        else:
            b = g.board
            sure = (daily or g.no_guess) and g.no_guess_ok
            self._line(296, f"{b.w}×{b.h}，{b.mines} 顆地雷{'' if sure else '，可能要猜'}")
        self._row(326, "怎麼排", {True: "保證不用猜", False: "隨機"}, daily or g.no_guess, None if daily else g.set_no_guess)
        self._row(406, "外觀", {key: look["name"] for key, look in g.LOOKS.items()}, g.theme_id, g.set_theme)
        cv.create_line(_LEFT, 480, _LEFT + _WIDE, 480, fill=cardart._mix(g.ground, "#000000", .12))
        font = FONT, self.fs(10)
        cv.create_text(_LEFT, 494, text=lines(cv, g.rule_text, font, _WIDE * self.s), anchor="nw", fill=theme.INK, font=font)
        self._line(606, self._best(), strong=True)
        cv.scale("all", 0, 0, self.s, self.s)
        self.hover.again()

    def _status(self) -> None:
        """剩幾顆、臉、幾秒。點臉是新局。"""
        cv, g = self.cv, self.game
        game_art.draw_panel(self, _LEFT, 16, _WIDE, 64, g.PAPER, g.PAPER, cardart._mix(g.ground, "#000000", .16))
        for x, tag, text, name in ((_LEFT + 52, "mines", self.mines, "地雷"), (_LEFT + _WIDE - 52, "secs", self.secs, "秒")):
            cv.create_text(x, 42, text=text, tags=tag, fill=theme.INK, font=(FONT, self.fs(19), "bold"))
            cv.create_text(x, 66, text=name, fill=theme.MUTED, font=(FONT, self.fs(9)))
        x0, y0, x1, y1 = _FACE
        cv.create_image((x0 + x1) / 2, (y0 + y1) / 2, image=self._face or "", tags="face")
        self.hit(*_FACE, g.new_game)

    def _row(self, y: float, title: str, choices: dict, now: Any, pick: Any, across: int = 0) -> None:
        game_table.heading(self, _LEFT, y, title, game_table.BLUE)
        across = across or len(choices)
        each = (_WIDE - 8 * (across - 1)) / across
        for n, (value, name) in enumerate(choices.items()):
            row, place = divmod(n, across)
            game_table.button(self, _LEFT + place * (each + 8), y + 15 + row * 42, each, 34, name,
                              None if pick is None else lambda value=value: pick(value), tone=game_table.BLUE, on=value == now)

    def _line(self, y: float, text: str, strong: bool = False) -> None:
        self.cv.create_text(_LEFT, y, text=text, anchor="w", fill=theme.INK if strong else theme.MUTED, font=(FONT, self.fs(10.5 if strong else 10)))

    def _best(self) -> str:
        """這一種盤面自己的最好成績；每日挑戰是今天的。"""
        g = self.game
        if g.mode_id == g.DAILY:
            secs = g.stats.get("daily", {}).get(g.daily_day)
            return f"今天完成了，{secs:.1f} 秒" if secs is not None else "今天還沒完成"
        rows = g.stats.get("best", {}).get(records.record_key(g.mode_id, g.diff_id, g.no_guess))
        return f"最佳紀錄 {rows[0]['secs']:.1f} 秒" if rows else "這一種還沒有紀錄"
