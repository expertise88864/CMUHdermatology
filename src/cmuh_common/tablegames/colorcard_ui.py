# -*- coding: utf-8 -*-
"""換色接龍視窗(使用者 2026-12-08)。你坐下方,電腦坐右家、對家、左家。"""
from __future__ import annotations

import random
from typing import Optional

from .. import cardart, game_table
from ..game_window import FONT, ScaledGameWindow
from ..cards import players
from ..cards.ui import level_box
from . import colorcard as cc

SEAT_NAMES = ("你", *(friend.name for friend in players.FRIENDS))
SHADE = "#2a3a57"                    # 名牌的底色
COLOR_HEX = ("#e53935", "#fbc02d", "#43a047", "#1e88e5")
SEAT_W = 180
CW, CH = 72, 107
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
        self._shown: tuple[Optional[cc.Game], int] = (None, 0)       # 上次畫的是哪一局、已經出了幾張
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
              cb=None, tag: str = "") -> None:
        cv = self.cv
        w, h = CW * small, CH * small
        wpx = cardart.px(self, w)
        img = cardart.color_card(None if c is None or c.wild else COLOR_HEX[c.color], wpx, cardart.px(self, h),
                                 wild=c is not None and c.wild, back=c is None, glow=glow, quad=COLOR_HEX)
        hifi = cardart.draw_image(self, x, y, img, wpx)        # 高畫質牌身;牌面文字仍用 Tk 疊上去
        if hifi and tag:
            cv.itemconfigure(cv.find_all()[-1], tags=tag)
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
        txt = c.face.replace("換色", "換色\n") if c.wild and len(c.face) > 2 else c.face
        cv.create_text(x + w / 2, y + h / 2, text=txt, fill="#1d1d1d" if not c.wild else "#ffffff", justify="center",
                       font=(FONT, self.fs((20 if not c.wild else 12) * small), "bold"), tags=tag)
        if not c.wild:
            cv.create_text(x + 9 * small, y + 7 * small, text=txt, anchor="nw", fill="#ffffff",
                           font=(FONT, self.fs(9 * small), "bold"), tags=tag)
        if cb is not None:
            self.hit(x, y, x + w, y + h, cb)

    def render_scene(self) -> None:
        g, cv, W, H = self.game, self.cv, self.W, self.H
        for p in (1, 2, 3):
            n = len(g.hands[p])
            x, y = {1: (W - 28 - SEAT_W, 116), 2: (W / 2 - 205, 28), 3: (28, 116)}[p]
            game_table.seat(self, x, y, SEAT_W, p, SEAT_NAMES[p], "剩一張！" if n == 1 else players.FRIENDS[p - 1].note, f"{n}",
                            turn=g.turn == p and not g.over, shade=SHADE)
            for k in range(min(n, 12)):
                if p == 2:
                    self._card(x + SEAT_W + 14 + k * 15, 22, None, small=.52)
                else:
                    self._card(x + (14 if p == 3 else SEAT_W - 14 - CW * .52), y + 58 + k * 10, None, small=.52)
        # 中間:牌堆、桌上最上面那張、目前顏色與方向
        top = H / 2 - 128
        self._pile(W / 2 - CW - 60, top)
        self._card(W / 2 - CW / 2 + 12, top, g.top, tag="fresh")
        x = W / 2 + CW / 2 + 40
        cv.create_oval(x, top + 18, x + 34, top + 52, fill=COLOR_HEX[g.color], outline="#ffffff", width=2)
        cv.create_text(x + 46, top + 35, text=f"現在：{cc.COLORS[g.color]}", anchor="w", fill="#ffffff",
                       font=(FONT, self.fs(12), "bold"))
        cv.create_text(x + 2, top + 76, text="逆時針 ↺" if g.dir == 1 else "順時針 ↻",
                       anchor="w", fill="#cfd8dc", font=(FONT, self.fs(10.5)))
        if g.log:
            p, c = g.log[-1]
            cv.create_text(W / 2, top + CH + 26, text=f"{SEAT_NAMES[p]}出了 {c.text}", fill="#ffe082",
                           font=(FONT, self.fs(11)))
        # 選顏色
        if self.pending_wild is not None:
            for k, col in enumerate(COLOR_HEX):
                x = W / 2 - 176 + k * 90
                tone = game_table.Tone((cardart._mix(col, "#ffffff", .15), cardart._mix(col, "#000000", .1), "#ffffff"), game_table.WOOD.off, "#ffffff")
                game_table.button(self, x, H / 2 + 46, 82, 48, cc.COLORS[k], lambda k=k: self.choose_color(k), tone=tone, on=True, size=13)
        # 你的手牌
        hand = g.hands[0]
        n = len(hand)
        my_turn = g.turn == 0 and not g.over
        game_table.seat(self, 28, H - CH - 102, SEAT_W, 0, "你", "剩一張！" if n == 1 else "", f"{n}", turn=my_turn, shade=SHADE)
        if n:
            gap = min(CW + 6, (W - 76 - CW) / max(1, n - 1))
            x0 = W / 2 - (gap * (n - 1) + CW) / 2
            opts = set(g.options(0)) if my_turn else set()
            for k, c in enumerate(hand):
                self._card(x0 + k * gap, H - CH - 30, c, glow=c == self.hint_card or c in opts,
                           cb=lambda c=c: self.play(c), tag=f"hand{k}")
                if c in opts:
                    self.hover.lift(self.hits[-1][:4], f"hand{k}")

    def _pile(self, x: float, y: float) -> None:
        """牌堆：輪到你時點一下就是抽牌。"""
        g = self.game
        left = len(g.stock)
        for k in range(min(3, left)):
            self._card(x + k * 3, y - k * 3, None, tag="pile")
        self.cv.create_text(x + CW / 2, y + CH + 26, text=f"牌堆 {left}", fill="#ffffff", font=(FONT, self.fs(10.5)))
        if left and g.turn == 0 and not g.over and self.pending_wild is None and g.drawn is None:
            box = x, y, x + CW + 6, y + CH
            self.hit(*box, self.draw)
            self.hover.lift(box, "pile")

    def scene_ready(self) -> None:
        """剛出的牌從那一家滑到桌上。"""
        g = self.game
        mark = g, len(g.log)
        game, count = self._shown
        self._shown = mark
        if game is g and len(g.log) > count:
            self.slide.come("fresh", *((0, 190), (330, 0), (0, -170), (-330, 0))[g.log[-1][0]])
