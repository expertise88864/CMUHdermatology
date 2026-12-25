# -*- coding: utf-8 -*-
"""麻將視窗(使用者 2026-12-08)。你坐下方,出牌順序:你 → 右家 → 對家 → 左家。

點手牌打出去;能胡、槓、碰、吃時畫面中間會出現按鈕(不要就按「過」)。
一局結束列出台數與得失分;累計分數和莊家會跟著進度一起留下來。莊家沒胡就換下一家當莊。
"""
from __future__ import annotations

import random
from collections.abc import Callable
from typing import Optional

from .. import cardart, game_art, game_table
from ..game_window import FONT, ScaledGameWindow
from . import mahjong as mj

SEAT_W = 184
TW, TH = 52, 72                  # 你的手牌大小
SW, SH = 30, 42                  # 桌上(打出去、吃碰槓)的牌
AI_DELAY_MS = 550
SUIT_COLOR = ("#c62828", "#1565c0", "#2e7d32")


class MahjongWindow(ScaledGameWindow):
    SAVE_FIELDS = ("game", "total", "hands_played", "dealer")
    SAVE_TYPES = (mj.Game, mj.Meld)
    FX_AGAIN = "下一局"
    FX_AGAIN_METHOD = "next_hand"

    def fx_title(self, result: str) -> str:
        g = self.game
        if g.winner is None:
            return "流局"
        if result == "win":
            return "自摸！" if g.self_drawn or g.loser is None else "胡了！"
        return "放槍了" if g.loser == 0 else "被自摸了" if g.self_drawn else "別家胡了"
    W, H = 1120, 760
    BG = "#1e5a45"
    FELT = True
    TEXT = 1.12

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="麻將", game_id="mahjong", records_path=records_path)
        self.rng = rng or random.Random()
        self.button("規則", lambda: self.show_text("麻將規則", mj.RULES))
        self.button("下一局", self.next_hand)
        self.button("提示", self.hint)
        self.win.bind("<F2>", lambda _e: self.next_hand())
        self.total = [0] * mj.PLAYERS
        self.hands_played = 0
        self.dealer = 0
        self.hint_tile: Optional[int] = None
        self._shown: tuple[Optional[mj.Game], int] = (None, 0)       # 上次畫的是哪一局、已經打出幾張
        self.new_hand()

    # ── 一局 ──
    def new_hand(self) -> None:
        self.cancel()
        self.game = mj.Game(random.Random(self.rng.randrange(1 << 30)), dealer=self.dealer,
                            round_wind=(self.hands_played // 4) % 4)
        if self.hands_played:                         # 累計分數和莊家要留著，還沒出牌就關掉也一樣
            self.touch()
        self.recorded = False
        self.hint_tile = None
        self.render()
        self._next()

    def next_hand(self) -> None:
        g = self.game
        if not g.over and self.hands_played:          # 打到一半重開:這局不算
            pass
        if g.over:
            if g.winner != g.dealer:                  # 莊家沒胡(流局也連莊):換下一家
                if g.winner is not None:
                    self.dealer = (self.dealer + 1) % mj.PLAYERS
            self.hands_played += 1
        self.new_hand()

    def finished(self) -> bool:
        return False

    def resumed(self) -> None:
        self.hint_tile = None
        self.recorded = False
        if self.game.over:                            # 上次停在一局結束:直接開下一局
            self.next_hand()
            self.touch()
            return
        self.render()
        self._next()

    def progress_note(self) -> str:
        return f"第 {self.hands_played + 1} 局，你累計 {self.total[0]:+d} 分"

    def _next(self) -> None:
        g = self.game
        if g.over:
            self._finish()
            return
        if g.phase == "claim" and g.last_discard is not None:
            who, t = g.last_discard
            if who != 0 and g.claim_options(0):
                self.say(f"{mj.NAMES[who]}打了「{mj.tile_name(t)}」：要的話按上面的按鈕，不要按「過」。")
                self.render()
                return
            self.later(AI_DELAY_MS, lambda: self.resolve(None))
            return
        if g.turn == 0:
            extra = "（可以自摸！）" if g.can_self_win(0) else ""
            self.say("輪到你：點一張手牌打出去。" + extra)
            self.render()
            return
        self.later(AI_DELAY_MS, self._ai_turn)

    def _ai_turn(self) -> None:
        g = self.game
        if g.over or g.phase != "discard" or g.turn == 0:
            return
        act = g.ai_turn_action(g.turn)
        if act[0] == "win":
            g.declare_self_win(g.turn)
        elif act[0] == "kong":
            g.self_kong(g.turn, act[1])
        else:
            g.discard(g.turn, act[1])
        self.render()
        self._next()

    def resolve(self, mine) -> None:
        """大家決定要不要剛打出的牌:電腦自己決定,你的選擇是 mine(None = 過)。"""
        g = self.game
        if g.over or g.phase != "claim" or g.last_discard is None:
            return
        who = g.last_discard[0]
        choices = {p: g.ai_claim(p) for p in range(1, mj.PLAYERS) if p != who}
        if who != 0:
            choices[0] = mine
        g.resolve_claims(choices)
        self.hint_tile = None
        self.render()
        self._next()

    def discard(self, t: int) -> None:
        g = self.game
        if g.over or g.turn != 0 or g.phase != "discard":
            return
        if g.discard(0, t):
            self.hint_tile = None
            self.render()
            self._next()

    def self_win(self) -> None:
        if self.game.declare_self_win(0):
            self.render()
            self._next()

    def self_kong(self, t: int) -> None:
        g = self.game
        if g.self_kong(0, t):
            self.render()
            self._next()

    def hint(self) -> None:
        g = self.game
        if g.over or g.turn != 0 or g.phase != "discard":
            return
        self.hint_tile = tile = g.ai_discard(0)
        self.render()
        self.say(f"建議打「{mj.tile_name(tile)}」。")

    def _finish(self) -> None:
        g = self.game
        if not self.recorded:
            for p in range(mj.PLAYERS):
                self.total[p] += g.scores[p]
        if g.winner == 0:
            res = "win"
        elif g.loser == 0 or (g.winner is not None and g.self_drawn):
            res = "loss"
        else:
            res = "draw"
        self.record(res)
        if g.winner is None:
            self.say("流局。按「下一局」（F2）繼續。")
        else:
            tai = sum(n for _n, n in g.result_tai)
            how = "自摸" if g.self_drawn or g.loser is None else f"胡{mj.NAMES[g.loser]}的牌"
            self.say(f"{mj.NAMES[g.winner]}{how}，{tai} 台。按「下一局」（F2）繼續。")
        self.render()

    # ── 畫面 ──
    def _tile(self, x: float, y: float, t: Optional[int], w: float = TW, h: float = TH, *, glow: bool = False,
              back: bool = False, cb=None, tag: str = "") -> None:
        cv = self.cv
        wpx, hpx = cardart.px(self, w), cardart.px(self, h)
        if back or t is None:                                # 高畫質牌(有厚度、陰影、完整牌面圖案)
            if not cardart.draw_image(self, x, y, cardart.tile(wpx, hpx, back=True, glow=glow), wpx):
                cv.create_rectangle(x, y, x + w, y + h, fill="#2e7d6b", outline="#e0f2f1", width=1)
            return
        if cardart.draw_image(self, x, y, cardart.mahjong(t, wpx, hpx, glow=glow), wpx):
            if tag:
                cv.itemconfigure(cv.find_all()[-1], tags=tag)
            if cb is not None:
                self.hit(x, y, x + w, y + h, cb)
            return
        cv.create_rectangle(x, y, x + w, y + h, fill="#fffbee", outline="#ffb300" if glow else "#8d8770",
                            width=4 if glow else 1)                # 退回 Tk 畫法
        size = w / TW
        if t < 27:
            cv.create_text(x + w / 2, y + h * .32, text=mj.NUM_CN[t % 9], fill="#3a2a1a",
                           font=(FONT, self.fs(15 * size), "bold"))
            cv.create_text(x + w / 2, y + h * .72, text=mj.SUIT_NAMES[t // 9], fill=SUIT_COLOR[t // 9],
                           font=(FONT, self.fs(15 * size), "bold"))
        elif t < 34:
            col = {31: "#c62828", 32: "#2e7d32", 33: "#1565c0"}.get(t, "#263238")
            if t == 33:
                cv.create_rectangle(x + w * .25, y + h * .25, x + w * .75, y + h * .75, outline=col, width=2)
            else:
                cv.create_text(x + w / 2, y + h / 2, text=mj.tile_name(t), fill=col, font=(FONT, self.fs(22 * size), "bold"))
        else:
            cv.create_text(x + w / 2, y + h / 2, text=mj.tile_name(t), fill="#8e24aa", font=(FONT, self.fs(14 * size), "bold"))
        if cb is not None:
            self.hit(x, y, x + w, y + h, cb)

    def _melds(self, x: float, y: float, p: int, scale: float = 1.0, wide: float = 9999) -> None:
        """吃碰槓和花牌；超過 `wide` 就換下一排。"""
        g = self.game
        w, h = SW * scale, SH * scale
        left = x
        for m in g.melds[p]:
            if x > left and x + len(m.tiles) * w > left + wide:
                x, y = left, y + h + 5
            for k, t in enumerate(m.tiles):
                self._tile(x, y, t, w, h, back=(m.kind == "kong" and not m.open and k in (0, 3)))
                x += w
            x += 8
        for t in g.flowers[p]:
            if x > left and x + w > left + wide:
                x, y = left, y + h + 5
            self._tile(x, y, t, w, h)
            x += w

    def _seats(self) -> None:
        g, W = self.game, self.W
        for p in (1, 2, 3):
            n = len(g.hands[p])
            x, y = {1: (W - 28 - SEAT_W, 112), 2: (W / 2 - 262, 26), 3: (28, 112)}[p]
            game_table.seat(self, x, y, SEAT_W, p, mj.NAMES[p], "莊家" if p == g.dealer else "", f"{self.total[p]:+d}",
                            turn=not g.over and g.turn == p and g.phase == "discard")
            if p == 2:
                for k in range(n):
                    self._tile(x + SEAT_W + 16 + k * 19, y + 8, None, 18, 27, back=True)
                self._melds(x + SEAT_W + 28 + n * 19, y + 6, p, .75)
            else:
                for k in range(n):
                    self._tile(x + 5 + (k % 9) * 19.5, y + 60 + (k // 9) * 31, None, 18, 27, back=True)
                self._melds(x + 5, y + 60 + (n + 8) // 9 * 31 + 6, p, .75, SEAT_W)

    def _middle(self) -> None:
        """中間的牌：第幾圈、還剩幾張；結束時寫台數和這一局的輸贏。"""
        g, cv, x, y = self.game, self.cv, self.W / 2, self.H / 2 - 90
        game_art.draw_panel(self, x - 118, y - 46, 236, 92, "#1c5240", "#123a2c", "#5f9c80")
        cv.create_text(x - 60, y, text=mj.HONOR_NAMES[g.round_wind], fill="#ffe082", font=(FONT, self.fs(26), "bold"))
        cv.create_line(x - 18, y - 26, x - 18, y + 26, fill="#3f7d63")
        cv.create_text(x + 48, y - 14, text=f"剩 {g.live()} 張", fill="#ffffff", font=(FONT, self.fs(13), "bold"))
        cv.create_text(x + 48, y + 14, text=f"莊家 {mj.NAMES[g.dealer]}", fill="#c4dccf", font=(FONT, self.fs(10)))

    def render_scene(self) -> None:
        cv, g, W, H = self.cv, self.game, self.W, self.H
        self._middle()
        # 各家打出去的牌:上下每排 8 張、左右每排 6 張,不壓到手牌與中間的資訊框
        areas = {0: (W / 2 - 120, H - 298, 8), 1: (W - 418, H / 2 - 200, 6), 2: (W / 2 - 120, 100, 8),
                 3: (238, H / 2 - 200, 6)}
        last = g.last_discard
        for p, (ax, ay, per) in areas.items():
            for k, t in enumerate(g.discards[p]):
                x, y = ax + (k % per) * SW, ay + (k // per) * SH
                glow = last is not None and last[0] == p and k == len(g.discards[p]) - 1
                self._tile(x, y, t, SW, SH, glow=glow, tag="fresh" if glow else "")
        self._seats()
        # 結束:亮出胡的人的牌與台數
        if g.over and g.winner is not None:
            if g.winner != 0:
                wx = W / 2 - len(g.hands[g.winner]) * SW / 2
                for k, t in enumerate(sorted(g.hands[g.winner])):
                    self._tile(wx + k * SW, H / 2 + 40, t, SW, SH)
            lines = "、".join(f"{n} {t}台" for n, t in g.result_tai) or "（沒有台）"
            cv.create_text(W / 2, H / 2 + 106, text=lines, fill="#ffe082", font=(FONT, self.fs(12), "bold"),
                           width=(W - 300) * self.s)
            cv.create_text(W / 2, H / 2 + 134, text="　".join(f"{mj.NAMES[p]} {g.scores[p]:+d}" for p in range(4)),
                           fill="#ffffff", font=(FONT, self.fs(11)))
        # 你的手牌
        hand = list(g.hands[0])
        drawn = g.last_drawn if (g.turn == 0 and g.phase == "discard" and g.last_drawn in hand) else None
        if drawn is not None:
            hand.remove(drawn)
        my_turn = not g.over and g.turn == 0 and g.phase == "discard"
        top = H - TH - 26
        wide = len(hand) * (TW + 2) + (TW + 16 if drawn is not None else 0)
        x0 = (W - wide) / 2
        row = [(x0 + k * (TW + 2), t) for k, t in enumerate(hand)]
        if drawn is not None:
            row.append((x0 + len(hand) * (TW + 2) + 16, drawn))
        for k, (x, t) in enumerate(row):
            self._tile(x, top, t, glow=t == self.hint_tile, cb=(lambda t=t: self.discard(t)) if my_turn else None, tag=f"hand{k}")
            if my_turn:
                self.hover.lift(self.hits[-1][:4], f"hand{k}")
        game_table.seat(self, 28, top - 62, SEAT_W, 0, "你", "莊家" if g.dealer == 0 else "", f"{self.total[0]:+d}", turn=my_turn)
        self._melds(28 + SEAT_W + 18, top - 60, 0)
        self._actions(my_turn)

    def _actions(self, my_turn: bool) -> None:
        """自摸、槓、胡、碰、吃、過。"""
        g = self.game
        todo: list[tuple[str, float, Callable[[], None], game_table.Tone]] = []
        gold, red = game_table.GOLD, game_table.RED
        if my_turn:
            if g.can_self_win(0):
                todo.append(("自摸！", 104, self.self_win, red))
            todo += [(f"槓 {mj.tile_name(t)}", 120, lambda t=t: self.self_kong(t), gold) for t in g.self_kongs(0)]
        if not g.over and g.phase == "claim" and g.last_discard and g.last_discard[0] != 0:
            taken = g.last_discard[1]
            for o in g.claim_options(0):
                if o == "win":
                    todo.append(("胡！", 94, lambda: self.resolve("win"), red))
                elif o in ("kong", "pung"):
                    todo.append(("槓" if o == "kong" else "碰", 84, lambda o=o: self.resolve(o), gold))
                else:
                    label = "吃 " + "".join(mj.NUM_CN[v % 9] for v in sorted((o[1], o[2], taken))) + mj.SUIT_NAMES[taken // 9]
                    todo.append((label, 134, lambda o=o: self.resolve(o), gold))
            if todo:
                todo.append(("過", 84, lambda: self.resolve(None), game_table.WOOD))
        x = self.W / 2 - (sum(w + 12 for _t, w, _c, _tone in todo) - 12) / 2
        for text, w, command, tone in todo:
            game_table.button(self, x, self.H / 2 + 160, w, 44, text, command, tone=tone, on=text != "過", size=13)
            x += w + 12

    def scene_ready(self) -> None:
        """剛打出來的牌從那一家滑到桌上。"""
        g = self.game
        count = sum(map(len, g.discards))
        game, before = self._shown
        self._shown = g, count
        if game is g and count > before and g.last_discard is not None:
            self.slide.come("fresh", *((0, 150), (150, 0), (0, -60), (-150, 0))[g.last_discard[0]])
