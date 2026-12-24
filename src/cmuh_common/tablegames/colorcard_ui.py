# -*- coding: utf-8 -*-
"""換色接龍視窗(使用者 2026-12-08)。你坐下方,電腦坐右家、對家、左家。"""
from __future__ import annotations

import random
from typing import Optional

from .. import cardart
from ..game_window import FONT, ScaledGameWindow
from ..cards import players
from ..cards.ui import level_box
from . import colorcard as cc

SEAT_NAMES = ("你", *(friend.name for friend in players.FRIENDS))
COLOR_HEX = ("#e53935", "#fbc02d", "#43a047", "#1e88e5")
CW, CH = 62, 92
AI_DELAY_MS = 750


class ColorCardWindow(ScaledGameWindow):
    FX_TITLES = {"win": "出完了！", "loss": "被搶先了"}
    SAVE_FIELDS = ("game", "pending_wild")
    SAVE_TYPES = (cc.Card, cc.Game)
    BG = "#24324a"
    FELT = True
    TEXT = 1.15

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="換色接龍", game_id="colorcard", records_path=records_path)
        self.rng = rng or random.Random()
        self.level = level_box(self.foot, records_path, "colorcard", self._set_level)
        self.button("規則", lambda: self.show_text("換色接龍規則", f"{cc.RULES}\n\n{players.about('colorcard')}"))
        self.button("新局", self.new_game)
        self.button("提示", self.hint)
        self.button("不出", self.pass_drawn)
        self.button("抽牌", self.draw)
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.pending_wild: Optional[cc.Card] = None      # 出了換色牌、正在選顏色
        self.hint_card: Optional[cc.Card] = None
        self.game = cc.Game(random.Random(self.rng.randrange(1 << 30)))
        self.render()
        self._next()

    def _set_level(self, level: str) -> None:
        self.level = level
        self.say(f"牌友換成「{players.LEVELS[level]}」，從下一手開始。")

    def new_game(self) -> None:
        self.cancel()
        self.game = cc.Game(random.Random(self.rng.randrange(1 << 30)))
        self.recorded = False
        self.pending_wild = None
        self.hint_card = None
        self.render()
        self._next()

    def resumed(self) -> None:
        self.hint_card, self.recorded = None, False
        self.render()
        if self.pending_wild is not None:
            self.say("選下一個顏色。")
        else:
            self._next()

    def progress_note(self) -> str:
        return f"你還有 {len(self.game.hands[0])} 張牌"

    # ── 流程 ──
    def _next(self) -> None:
        g = self.game
        if g.over:
            res = "win" if g.winner == 0 else "loss"
            self.record(res)
            self.say("你贏了！（F2 新局）" if res == "win" else f"{SEAT_NAMES[g.winner or 0]}先出完了，再來一局？")
            return
        if g.turn != 0:
            self.say(f"{SEAT_NAMES[g.turn]}出牌中…")
            self.later(AI_DELAY_MS, self._ai)
            return
        if g.drawn is not None:
            self.say(f"抽到 {g.drawn.text}，可以馬上出，或按「不出」。")
        elif g.options(0):
            self.say("輪到你：點一張發亮的牌。")
        else:
            self.say("沒有牌能出：按「抽牌」。")

    def _ai(self) -> None:
        g = self.game
        if g.over or g.turn == 0:
            return
        players.move(g, g.turn, self.level, self.rng)
        self.render()
        self._next()

    def play(self, c: cc.Card) -> None:
        g = self.game
        if g.over or g.turn != 0 or c not in g.options(0):
            return
        self.hint_card = None
        if c.wild:
            self.pending_wild = c
            self.render()
            self.say("選下一個顏色。")
            return
        g.play(0, c)
        self.render()
        self._next()

    def choose_color(self, color: int) -> None:
        g, c = self.game, self.pending_wild
        if c is None:
            return
        self.pending_wild = None
        g.play(0, c, color)
        self.render()
        self._next()

    def draw(self) -> None:
        g = self.game
        if g.over or g.turn != 0 or self.pending_wild is not None:
            return
        self.touch()
        if g.drawn is None and g.options(0):
            self.say("你有牌可以出喔（也可以照規則抽一張）。")
        g.draw(0)
        self.render()
        self._next()

    def pass_drawn(self) -> None:
        if self.game.pass_drawn(0):
            self.render()
            self._next()

    def hint(self) -> None:
        g = self.game
        if g.over or g.turn != 0:
            return
        mv = g.suggest(0)
        self.hint_card = mv[0] if mv else None
        self.render()
        self.say(f"建議出 {mv[0].text}。" if mv else "建議抽牌。")

    # ── 畫面 ──
    def _card(self, x: float, y: float, c: Optional[cc.Card], *, glow: bool = False, small: float = 1.0,
              cb=None) -> None:
        cv = self.cv
        w, h = CW * small, CH * small
        wpx = cardart.px(self, w)
        img = cardart.color_card(None if c is None or c.wild else COLOR_HEX[c.color], wpx, cardart.px(self, h),
                                 wild=c is not None and c.wild, back=c is None, glow=glow, quad=COLOR_HEX)
        hifi = cardart.draw_image(self, x, y, img, wpx)        # 高畫質牌身;牌面文字仍用 Tk 疊上去
        if c is None:
            if not hifi:
                cv.create_rectangle(x, y, x + w, y + h, fill="#2b2b2b", outline="#ffffff", width=2)
                cv.create_oval(x + w * .2, y + h * .3, x + w * .8, y + h * .7, fill="#e53935", outline="")
            return
        if not hifi:
            fill = "#3a3a3a" if c.wild else COLOR_HEX[c.color]
            cv.create_rectangle(x, y, x + w, y + h, fill=fill, outline="#ffe082" if glow else "#ffffff",
                                width=5 if glow else 2)
            cv.create_oval(x + w * .12, y + h * .22, x + w * .88, y + h * .78, fill="#ffffff", outline="")
            if c.wild:
                for k, col in enumerate(COLOR_HEX):
                    cv.create_arc(x + w * .2, y + h * .3, x + w * .8, y + h * .7, start=90 * k, extent=90, fill=col,
                                  outline="")
        txt = c.face
        cv.create_text(x + w / 2, y + h / 2, text=txt, fill="#1d1d1d" if not c.wild else "#ffffff",
                       font=(FONT, self.fs((18 if len(txt) <= 2 else 11) * small), "bold"))
        cv.create_text(x + 8 * small, y + 6 * small, text=txt, anchor="nw", fill="#ffffff",
                       font=(FONT, self.fs(9 * small), "bold"))
        if cb is not None:
            self.hit(x, y, x + w, y + h, cb)

    def render_scene(self) -> None:
        g, cv, W, H = self.game, self.cv, self.W, self.H
        # 三家電腦
        for p, (x, y, horiz) in {1: (W - 110, 200, False), 2: (W / 2 - 110, 20, True), 3: (40, 200, False)}.items():
            n = len(g.hands[p])
            for k in range(min(n, 12)):
                if horiz:
                    self._card(x + k * 16, y, None, small=.55)
                else:
                    self._card(x, y + k * 12, None, small=.55)
            turn = g.turn == p and not g.over
            label = f"{SEAT_NAMES[p]}　{n} 張" + ("　剩一張！" if n == 1 else "") + ("　◀" if turn else "")
            lx, ly, anchor = ((x + 110, y + 66, "center") if horiz else
                              ((x - 10, y + 230, "w") if p == 3 else (x + 44, y + 230, "e")))
            cv.create_text(lx, ly, text=label, anchor=anchor, fill="#ffe082" if turn else "#ffffff",
                           font=(FONT, self.fs(11), "bold"))
        # 中間:牌堆、桌上最上面那張、目前顏色與方向
        self._card(W / 2 - 110, H / 2 - 110, None)
        cv.create_text(W / 2 - 79, H / 2 - 4, text=f"牌堆 {len(g.stock)}", fill="#ffffff", font=(FONT, self.fs(10)))
        self._card(W / 2 + 10, H / 2 - 110, g.top)
        cv.create_oval(W / 2 + 90, H / 2 - 100, W / 2 + 130, H / 2 - 60, fill=COLOR_HEX[g.color], outline="#ffffff",
                       width=2)
        cv.create_text(W / 2 + 160, H / 2 - 80, text=f"現在：{cc.COLORS[g.color]}", anchor="w", fill="#ffffff",
                       font=(FONT, self.fs(11), "bold"))
        cv.create_text(W / 2 + 160, H / 2 - 50, text="方向：" + ("逆時針 ↺" if g.dir == 1 else "順時針 ↻"),
                       anchor="w", fill="#cfd8dc", font=(FONT, self.fs(10)))
        if g.log:
            p, c = g.log[-1]
            cv.create_text(W / 2, H / 2 + 20, text=f"{SEAT_NAMES[p]}出了 {c.text}", fill="#ffe082",
                           font=(FONT, self.fs(11)))
        # 選顏色
        if self.pending_wild is not None:
            for k, col in enumerate(COLOR_HEX):
                x = W / 2 - 170 + k * 90
                cv.create_rectangle(x, H / 2 + 50, x + 70, H / 2 + 100, fill=col, outline="#ffffff", width=3)
                cv.create_text(x + 35, H / 2 + 75, text=cc.COLORS[k], fill="#ffffff", font=(FONT, self.fs(12), "bold"))
                self.hit(x, H / 2 + 50, x + 70, H / 2 + 100, lambda k=k: self.choose_color(k))
        # 你的手牌
        hand = g.hands[0]
        n = len(hand)
        if n:
            gap = min(CW + 6, (W - 120) / n)
            x0 = W / 2 - (gap * (n - 1) + CW) / 2
            opts = set(g.options(0)) if g.turn == 0 and not g.over else set()
            for k, c in enumerate(hand):
                lift = 16 if c in opts else 0
                self._card(x0 + k * gap, H - CH - 30 - lift, c, glow=c == self.hint_card or c in opts,
                           cb=lambda c=c: self.play(c))
        cv.create_text(W / 2, H - 12, text=f"你　{n} 張" + ("　剩一張！" if n == 1 else ""),
                       fill="#ffe082" if g.turn == 0 and not g.over else "#ffffff", font=(FONT, self.fs(11), "bold"))
