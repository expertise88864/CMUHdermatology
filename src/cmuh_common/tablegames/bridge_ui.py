# -*- coding: utf-8 -*-
"""橋牌視窗(使用者 2026-12-08;簡化叫牌)。你坐南,同伴北家。

叫牌:輪到你時點中間的叫品(或 Pass)。打牌:點發亮的牌;你是莊家時北家(夢家)的牌也由你點。
同伴當莊家時你是夢家,電腦會幫你們打,你看著就好。
"""
from __future__ import annotations

import random
from typing import Optional

from .. import cardart
from ..cards.deck import Card
from ..game_window import FONT, ScaledGameWindow
from . import bridge as br

CW, CH = 54, 78
AI_DELAY_MS = 650


class BridgeWindow(ScaledGameWindow):
    FX_TITLES = {"win": "這副贏了！", "loss": "這副輸了", "draw": "平分秋色"}
    SAVE_FIELDS = ("game", "total", "dealer")
    SAVE_TYPES = (br.Game, Card)
    FX_AGAIN = "下一副"
    FX_AGAIN_METHOD = "new_deal"
    W, H = 1040, 720
    BG = "#1f4f3a"
    FELT = True

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="橋牌", game_id="bridge", records_path=records_path)
        self.rng = rng or random.Random()
        self.button("規則", lambda: self.show_text("橋牌規則", br.RULES))
        self.button("下一副", self.new_deal)
        self.win.bind("<F2>", lambda _e: self.new_deal())
        self.dealer = 0
        self.total = [0, 0]
        self.new_deal()

    def new_deal(self) -> None:
        self.cancel()
        g = getattr(self, "game", None)
        going_on = any(self.total) or (g is not None and g.phase == "over" and self._touched is g)
        if g is not None and g.phase == "over":
            self.dealer = (g.dealer + 1) % 4       # 用這副真正的莊家(四家 pass 重發時引擎已經換過,外審第 1 輪)
        self.game = br.Game(random.Random(self.rng.randrange(1 << 30)), dealer=self.dealer)
        if going_on:                               # 累計分數和莊家要留著，還沒叫牌就關掉也一樣
            self.touch()
        self.recorded = False
        self.render()
        self._next()

    def finished(self) -> bool:
        return False                                  # 累計分數要留著,下一副接著算

    def resumed(self) -> None:
        self.recorded = False
        if self.game.phase == "over":
            self.new_deal()
            self.touch()
            return
        self.render()
        self._next()

    def progress_note(self) -> str:
        return f"累計 南北 {self.total[0]}：東西 {self.total[1]}"

    def _human_controls(self, p: int) -> bool:
        g = self.game
        return g.controller(p) == 0 if g.phase == "play" else p == 0

    def _next(self) -> None:
        g = self.game
        if g.phase == "over" and g.contract is not None and g.declarer is not None:
            ns, ew, made = g.score()
            if not self.recorded:
                self.total[0] += ns
                self.total[1] += ew
            self.record(g.result())
            lv, st = g.contract
            side = "南北" if br.team(g.declarer) == 0 else "東西"
            self.say(f"{side} {lv}{br.STRAINS[st]}：{'做成' if made else '沒做成'}（拿到 {g.tricks_won[br.team(g.declarer)]} 墩）"
                     f"　這副 南北 {ns} : 東西 {ew}　累計 {self.total[0]} : {self.total[1]}（F2 下一副）")
            self.render()
            return
        if g.phase == "bidding":
            if g.turn == 0:
                self.say("輪到你叫牌：點中間的叫品，或 Pass。")
                self.render()
                return
            self.say(f"{br.SEATS[g.turn]}家叫牌中…")
            self.later(AI_DELAY_MS, self._ai_bid)
            return
        if self._human_controls(g.turn):
            who = "你" if g.turn == 0 else "夢家（北）"
            self.say(f"輪到{who}出牌：點發亮的牌。")
            self.render()
            return
        self.say(f"{br.SEATS[g.turn]}家出牌中…")
        self.later(AI_DELAY_MS, self._ai_play)

    def _ai_bid(self) -> None:
        g = self.game
        if g.phase != "bidding" or g.turn == 0:
            return
        g.bid(g.turn, g.ai_bid(g.turn))
        self.render()
        self._next()

    def _ai_play(self) -> None:
        g = self.game
        if g.phase != "play" or self._human_controls(g.turn):
            return
        g.play(g.turn, g.ai_card(g.turn))
        self.render()
        self._next()

    def bid(self, b) -> None:
        g = self.game
        if g.phase == "bidding" and g.turn == 0 and g.bid(0, b):
            self.render()
            self._next()

    def play(self, p: int, c: Card) -> None:
        g = self.game
        if g.phase == "play" and g.turn == p and self._human_controls(p) and g.play(p, c):
            self.render()
            self._next()

    # ── 畫面 ──
    def _card(self, x: float, y: float, c: Optional[Card], *, up: bool = True, glow: bool = False, small: float = 1.0,
              cb=None, hit_w: Optional[float] = None) -> None:
        cv = self.cv
        w, h = CW * small, CH * small
        wpx = cardart.px(self, w)
        face = up and c is not None
        img = cardart.poker(c.rank if face and c else None, c.suit if face and c else None, wpx, cardart.px(self, h),
                            up=face, glow=glow)
        if cardart.draw_image(self, x, y, img, wpx):          # 高畫質牌面;不行才用下面的 Tk 畫法
            if cb is not None and face:
                self.hit(x, y, x + (hit_w if hit_w is not None else w), y + h, cb)
            return
        if not up or c is None:
            cv.create_rectangle(x, y, x + w, y + h, fill="#3b5ba5", outline="#ffffff", width=2)
            return
        cv.create_rectangle(x, y, x + w, y + h, fill="#fffdf8", outline="#f2c94c" if glow else "#555555",
                            width=4 if glow else 1)
        color = "#c62828" if c.red else "#1d1d1d"
        cv.create_text(x + 6 * small, y + 4 * small, text=c.rank_text + "♣♦♥♠"[c.suit], anchor="nw", fill=color,
                       font=(FONT, self.fs(12 * small), "bold"))          # 牌角有花色:疊起來也認得出
        cv.create_text(x + w / 2, y + h * .62, text="♣♦♥♠"[c.suit], fill=color, font=(FONT, self.fs(20 * small)))
        if cb is not None:                               # 被下一張蓋住的牌只點得到露出來的那一段
            self.hit(x, y, x + (hit_w if hit_w is not None else w), y + h, cb)

    def _hand_row(self, p: int, x0: float, y: float, up: bool, gap: float = 40, small: float = 1.0) -> None:
        g = self.game
        hand = g.hands[p]
        mine = g.phase == "play" and g.turn == p and self._human_controls(p)
        legal = set(g.legal_cards(p)) if mine else set()
        for k, c in enumerate(hand):
            last = k == len(hand) - 1
            if c in legal:
                cb = (lambda c=c, p=p: self.play(p, c))
            elif mine:                                   # 不能出的牌也接住點擊,不會穿透到底下那張(外審第 2 輪)
                cb = (lambda: self.say("這張現在不能出：有同花色要跟出同花色。"))
            else:
                cb = None
            self._card(x0 + k * gap, y, c, up=up, glow=c in legal, small=small, cb=cb,
                       hit_w=None if last else gap)

    def _hand_col(self, p: int, x: float, y0: float, up: bool) -> None:
        g = self.game
        for k, c in enumerate(g.hands[p]):
            self._card(x, y0 + k * 26, c, up=up, small=.75)

    def render_scene(self) -> None:
        cv, g, W, H = self.cv, self.game, self.W, self.H
        dummy_up = g.dummy_visible
        # 南(你)
        self._hand_row(0, W / 2 - (len(g.hands[0]) - 1) * 20 - CW / 2, H - CH - 30, True)
        # 北:是夢家且攤牌了才看得到
        north_up = dummy_up and g.dummy == 2
        self._hand_row(2, W / 2 - (len(g.hands[2]) - 1) * 20 - CW / 2, 30, north_up)
        self._hand_col(1, 30, 150, dummy_up and g.dummy == 1)
        self._hand_col(3, W - 30 - CW * .75, 150, dummy_up and g.dummy == 3)
        for p, (x, y) in {0: (W / 2, H - 14), 1: (70, 130), 2: (W / 2, 125), 3: (W - 70, 130)}.items():
            tag = ""
            if g.declarer is not None:
                tag = "（莊家）" if p == g.declarer else ("（夢家）" if p == g.dummy else "")
            turn = g.phase != "over" and g.turn == p
            cv.create_text(x, y, text=f"{br.SEATS[p]}{'・你' if p == 0 else ''}{tag}" + ("◀" if turn else ""),
                           fill="#ffe082" if turn else "#ffffff", font=(FONT, self.fs(11), "bold"))
        # 中間
        cx, cy = W / 2, H / 2 - 10
        if g.phase == "bidding":
            cv.create_text(cx, 175, text="叫牌", fill="#ffe082", font=(FONT, self.fs(12), "bold"))
            cols = [(k + g.dealer) % 4 for k in range(4)]
            for j, p in enumerate(cols):
                cv.create_text(cx - 150 + j * 100, 200, text=br.SEATS[p], fill="#ffffff", font=(FONT, self.fs(10), "bold"))
            for k, (_p, b) in enumerate(g.bids[-16:]):
                row, col = divmod(k, 4)
                cv.create_text(cx - 150 + col * 100, 224 + row * 22, text=br.bid_text(b), fill="#c8e6c9",
                               font=(FONT, self.fs(10)))
            if g.turn == 0:
                for lv in range(1, 8):
                    for st in range(5):
                        b = (lv, st)
                        ok = g.legal_bid(b)
                        x, y = cx - 190 + st * 76, 330 + (lv - 1) * 30
                        cv.create_rectangle(x, y, x + 70, y + 26, fill="#fffdf8" if ok else "#35624d", outline="#a5d6a7")
                        cv.create_text(x + 35, y + 13, text=br.bid_text(b),
                                       fill=("#c62828" if st in (1, 2) else "#1d1d1d") if ok else "#5b8a74",
                                       font=(FONT, self.fs(10), "bold"))
                        if ok:
                            self.hit(x, y, x + 70, y + 26, lambda b=b: self.bid(b))
                cv.create_rectangle(cx + 200, 330, cx + 280, 366, fill="#b0bec5", outline="#ffffff")
                cv.create_text(cx + 240, 348, text="Pass", fill="#1d1d1d", font=(FONT, self.fs(11), "bold"))
                self.hit(cx + 200, 330, cx + 280, 366, lambda: self.bid(None))
            return
        if g.contract is None or g.declarer is None:
            return
        lv, st = g.contract
        cv.create_text(cx, cy - 120, text=f"合約 {lv}{br.STRAINS[st]}　莊家 {br.SEATS[g.declarer]}",
                       fill="#ffe082", font=(FONT, self.fs(12), "bold"))
        cv.create_text(cx, cy - 96, text=f"墩數　南北 {g.tricks_won[0]}　東西 {g.tricks_won[1]}",
                       fill="#ffffff", font=(FONT, self.fs(10)))
        shown = g.trick or (g.last_trick if g.phase == "over" or not g.trick else [])
        pos = {0: (cx - CW / 2, cy + 20), 1: (cx - CW * 1.8, cy - 40), 2: (cx - CW / 2, cy - 80),
               3: (cx + CW * .8, cy - 40)}
        for p, c in shown:
            self._card(*pos[p], c)
