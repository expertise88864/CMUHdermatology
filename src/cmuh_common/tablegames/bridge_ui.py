# -*- coding: utf-8 -*-
"""橋牌視窗(使用者 2026-12-08;簡化叫牌)。你坐南,同伴北家。

叫牌:輪到你時點中間的叫品(或 Pass)。打牌:點發亮的牌;你是莊家時北家(夢家)的牌也由你點。
同伴當莊家時你是夢家,電腦會幫你們打:可以看著,也可以按「直接打完」。牌友在想時點一下桌面就不用等。
"""
from __future__ import annotations

import random
import time
from typing import Any, Optional

from .. import cardart, game_art, game_table
from ..cards.coach import Coach
from ..cards.deck import Card
from ..cards.flight import Flight
from ..cards.players import FRIENDS
from ..game_window import FONT, ScaledGameWindow
from . import bridge as br

SEAT_W = 176
NAMES = ("你", *(friend.name for friend in FRIENDS))         # 南、西、北（同伴）、東
CW, CH = 62, 88
AI_DELAY_MS = 450                                            # 出一張牌
TRICK_MS = 950                                               # 一墩打完，看清楚是誰贏
FAST_MS = 40                                                 # 「直接打完」
TWICE_MS = 250                                               # 剛出一張牌，這麼短的時間內再點不算：連點不會多出一張


class BridgeWindow(ScaledGameWindow):
    FX_TITLES = {"win": "這副贏了！", "loss": "這副輸了", "draw": "平分秋色"}
    SAVE_FIELDS = ("game", "total", "dealer")
    SAVE_TYPES = (br.Game, Card)
    SAVE_NEW = ("voids",)
    FX_AGAIN = "下一副"
    FX_AGAIN_METHOD = "new_deal"
    W, H = 1040, 720
    BG = cardart.TABLE
    FELT = True
    TEXT = 1.12
    MORE = True

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="橋牌", game_id="bridge", records_path=records_path)
        self.rng = rng or random.Random()
        self.button("提示", self.hint)
        self.win.bind("<F2>", lambda _e: self.new_deal())
        self.dealer = 0
        self.total = [0, 0]
        self.flight = Flight(self)
        self._fast = False                                           # 你是夢家，按了「直接打完」
        self.advice: tuple = ()                                      # 提示：（叫什麼或出哪張,）
        self._played = 0.0                                           # 你上一張牌是什麼時候出的
        self.coach = Coach(self)
        self.new_deal()

    def fill_more(self, menu: Any) -> None:
        menu.add_command(label="換一副牌", accelerator="F2", command=self.new_deal)
        menu.add_command(label="規則", command=lambda: self.show_text("橋牌規則", br.RULES))

    def pause_clock(self, paused: bool) -> None:
        """收起來時牌友也停手，叫回來再接著打。"""
        if paused:
            self.cancel()
        elif self.game.phase != "over":
            self._next()

    def new_deal(self) -> None:
        self.cancel()
        self.coach.start()
        g = getattr(self, "game", None)
        going_on = any(self.total) or (g is not None and g.phase == "over" and self._touched is g)
        if g is not None and g.phase == "over":
            self.dealer = (g.dealer + 1) % 4       # 用這副真正的莊家(四家 pass 重發時引擎已經換過,外審第 1 輪)
        self.game = br.Game(random.Random(self.rng.randrange(1 << 30)), dealer=self.dealer)
        if going_on:                               # 累計分數和莊家要留著，還沒叫牌就關掉也一樣
            self.touch()
        self.recorded = self._fast = False
        self.render()
        self._next()

    def finished(self) -> bool:
        return False                                  # 累計分數要留著,下一副接著算

    def resumed(self) -> None:
        self.recorded = self._fast = False
        if self.game.phase == "over":
            self.new_deal()
            self.touch()
            return
        self.render()
        self._next()

    def progress_note(self) -> str:
        return f"累計 你們 {self.total[0]}：對方 {self.total[1]}"

    def _human_controls(self, p: int) -> bool:
        g = self.game
        return g.controller(p) == 0 if g.phase == "play" else p == 0

    def hint(self) -> None:
        g = self.game
        if g.phase == "bidding" and g.turn == 0:
            pick, why = g.think_bid(0)
            name = br.bid_text(pick)
        elif g.phase == "play" and self._human_controls(g.turn):
            pick, why = g.clever_card(g.turn, self.rng)
            name = str(pick)
        else:
            return
        self.advice = (pick,)
        self.render()
        self.say(f"建議{'叫' if g.phase == 'bidding' else '出'} {name}：{why}")

    def _next(self) -> None:
        g = self.game
        self.advice = ()
        if g.phase == "over" and g.contract is not None and g.declarer is not None:
            ns, ew, made = g.score()
            if not self.recorded:
                self.total[0] += ns
                self.total[1] += ew
            side = br.team(g.declarer)
            need, got = g.contract[0] + 6, g.tricks_won[side]
            told = (f"{('你們', '對方')[side]}叫 {br.bid_text(g.contract)}，要 {need} 墩，拿到 {got} 墩，{'做成了' if made else f'差 {need - got} 墩'}。"
                    f"{f'你們 +{ns} 分' if ns else f'對方 +{ew} 分'}，累計 你們 {self.total[0]}：對方 {self.total[1]}")
            self.record(g.result())
            self.say(f"{told}（F2 下一副）")
            self.render()
            return
        if g.phase == "bidding":
            again = "四家都 Pass，重新發牌。" if g.passed_out and len(g.bids) < 4 else ""
            if g.turn == 0:
                self.say(f"{again}輪到你叫牌：點中間的叫品，或按 Pass。")
                self.render()
                return
            self.say(f"{again}{NAMES[g.turn]}（{br.SEATS[g.turn]}）叫牌中…")
            self.later(AI_DELAY_MS, self._ai_bid)
            return
        if self._human_controls(g.turn):
            who = "輪到你出牌：點" if g.turn == 0 else f"換{NAMES[2]}那一手，也由你出：點上面"
            self.say(f"{who}發亮的牌。")
            self.render()
            return
        self.say(f"{NAMES[g.turn]}（{br.SEATS[g.turn]}）出牌中…" if g.declarer != 2 else f"你是夢家，{NAMES[2]}幫你們打。看著就好，也可以按「直接打完」。")
        self.later(FAST_MS if self._fast else TRICK_MS if not g.trick and g.last_trick else AI_DELAY_MS, self._ai_play)

    def _fx_detail(self) -> str:
        """卡片窄一點，兩行寫短的：要幾墩、拿到幾墩；這副和累計的分數。"""
        g = self.game
        if g.contract is None or g.declarer is None:
            return ""
        side, (ns, ew, _made) = br.team(g.declarer), g.score()
        return (f"{('你們', '對方')[side]}叫 {br.bid_text(g.contract)} 要 {g.contract[0] + 6} 墩，拿到 {g.tricks_won[side]} 墩\n"
                f"{f'你們 +{ns}' if ns else f'對方 +{ew}'}，累計 {self.total[0]}：{self.total[1]}")

    def finish_fast(self) -> None:
        """你是夢家：剩下的很快打完。"""
        g = self.game
        if g.phase == "play" and g.declarer == 2:
            self._fast = True
            self.hurry()

    def hurry(self) -> None:
        """牌友在想的時候點一下桌面：馬上叫、馬上出。"""
        g = self.game
        if self._after is None or g.phase == "over" or (g.turn == 0 if g.phase == "bidding" else self._human_controls(g.turn)):
            return
        self.cancel()
        (self._ai_bid if g.phase == "bidding" else self._ai_play)()

    def _click(self, e) -> None:
        x, y = (e.x - self.ox) / self.s, (e.y - self.oy) / self.s
        if not self.fx.active and 130 < y < self.H * .75 and not any(box[0] <= x <= box[2] and box[1] <= y <= box[3] for box in self.hits):
            self.hurry()
            return
        super()._click(e)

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
        g.play(g.turn, g.clever_card(g.turn, self.rng)[0])
        self.render()
        self._next()

    def bid(self, b) -> None:
        g = self.game
        if g.phase == "bidding" and g.turn == 0 and g.bid(0, b):
            self.coach.did()
            self.render()
            self._next()

    def _pick(self, p: int, c: Card) -> None:
        """點了一張牌。自己贏了一墩會馬上再輪到自己，連點的第二下不能算。"""
        if (time.monotonic() - self._played) * 1000 >= TWICE_MS:
            self.play(p, c)

    def play(self, p: int, c: Card) -> None:
        g = self.game
        if g.phase == "play" and g.turn == p and self._human_controls(p) and g.play(p, c):
            self._played = time.monotonic()
            self.coach.did()
            self.render()
            self._next()

    # ── 畫面 ──
    def _card(self, x: float, y: float, c: Optional[Card], *, up: bool = True, glow: bool = False, small: float = 1.0,
              cb=None, hit_w: Optional[float] = None, tag: str = "") -> None:
        cv = self.cv
        w, h = CW * small, CH * small
        wpx = cardart.px(self, w)
        face = up and c is not None
        img = cardart.poker(c.rank if face and c else None, c.suit if face and c else None, wpx, cardart.px(self, h),
                            up=face, glow=glow)
        if cardart.draw_image(self, x, y, img, wpx):          # 高畫質牌面;不行才用下面的 Tk 畫法
            if tag:
                cv.itemconfigure(cv.find_all()[-1], tags=tag)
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
            hinted = mine and self.advice == (c,)
            if c in legal:
                cb = (lambda c=c, p=p: self._pick(p, c))
            elif mine:                                   # 不能出的牌也接住點擊,不會穿透到底下那張(外審第 2 輪)
                cb = (lambda: self.say("這張現在不能出：有同花色要跟出同花色。"))
            else:
                cb = None
            if up:
                w, h = CW * small, CH * small
                self.flight.put(c, f"hand{p}-{k}", x0 + k * gap + w / 2, y - (18 if hinted else 0) + h / 2, w, h, wait=k * 26 if self.flight.dealt else 0,
                                start=(self.W / 2, self.H / 2) if self.flight.dealt else None)
            self._card(x0 + k * gap, y - (18 if hinted else 0), c, up=up, glow=c in legal, small=small, cb=cb,
                       hit_w=None if last else gap, tag=f"hand{p}-{k}")
            if c in legal:
                self.hover.lift(self.hits[-1][:4], f"hand{p}-{k}")

    def _hand_col(self, p: int, x: float, y0: float, up: bool) -> None:
        g = self.game
        for k, c in enumerate(g.hands[p]):
            self._card(x, y0 + k * 22, c, up=up, small=.75)

    def render_scene(self) -> None:
        cv, g, W, H = self.cv, self.game, self.W, self.H
        self.flight.begin(g)
        self.coach.clear()
        dummy_up = g.dummy_visible
        north_up = dummy_up and g.dummy == 2                 # 夢家攤牌了才看得到
        gap = 42
        self._hand_row(0, W / 2 - (len(g.hands[0]) - 1) * gap / 2 - CW / 2, H - CH - 30, True, gap)
        self._hand_row(2, W / 2 - 366 + SEAT_W + 16, 26, north_up, *((gap,) if north_up else (24, .6)))
        self._hand_col(1, 30, 182, dummy_up and g.dummy == 1)
        self._hand_col(3, W - 30 - CW * .75, 182, dummy_up and g.dummy == 3)
        for p, (x, y) in {0: (28, H - CH - 92), 1: (28, 124), 2: (W / 2 - 366, 46), 3: (W - 28 - SEAT_W, 124)}.items():
            role = "" if g.declarer is None else "　莊家" if p == g.declarer else "　夢家" if p == g.dummy else ""
            game_table.seat(self, x, y, SEAT_W, p, NAMES[p], f"{br.SEATS[p]}{('　同伴' if role else '　你的同伴') if p == 2 else ''}{role}",
                            turn=g.phase != "over" and g.turn == p)
        # 中間
        cx, cy = W / 2, H / 2 - 10
        if g.phase == "bidding":
            self._bidding(cx)
            return
        if g.contract is None or g.declarer is None:
            return
        game_art.draw_panel(self, cx + 165, cy - 126, 254, 92, "#1d5440", "#133c2d", "#5f9c80")
        for k, line in enumerate(self._target()):
            cv.create_text(cx + 292, cy - 104 + k * 25, text=line, fill="#ffffff" if k else "#ffe082", font=(FONT, self.fs(10 if k else 12), "normal" if k else "bold"))
        shown = g.trick or (g.last_trick if g.phase == "over" or not g.trick else [])
        pos = {0: (cx - CW / 2, cy + 44), 1: (cx - CW * 1.75, cy - 24), 2: (cx - CW / 2, cy - 92),
               3: (cx + CW * .75, cy - 24)}
        home = ((W / 2, H - 74), (54, H / 2), (W / 2 - 60, 60), (W - 54, H / 2))
        for p, c in shown:
            self.flight.put(c, f"trick{p}", pos[p][0] + CW / 2, pos[p][1] + CH / 2, CW, CH, start=None if self.flight.dealt else home[p], flies=True)
            self._card(*pos[p], c, tag=f"trick{p}")
        if g.phase == "play" and self._human_controls(g.turn):
            self.coach.draw("play", cx, 516)
        if g.phase == "play" and g.declarer == 2 and not self._fast:
            game_table.button(self, W - 192, H - CH - 96, 164, 42, "直接打完", self.finish_fast, tone=game_table.GOLD, on=True, size=12)

    def _target(self) -> tuple[str, str, str]:
        """合約那塊板子的三行：王牌是哪個、莊家那邊要幾墩、另一邊再幾墩就擋下來。"""
        g = self.game
        assert g.contract is not None and g.declarer is not None
        lv, st = g.contract
        side, need = br.team(g.declarer), lv + 6
        us, them = ("你們", "對方") if side == 0 else ("對方", "你們")
        got, lost = g.tricks_won[side], g.tricks_won[1 - side]
        return (f"合約 {br.bid_text(g.contract)}，{'沒有王牌' if st == br.NT else f'{br.STRAINS[st]} 是王牌'}",
                f"{us}要 {need} 墩，拿到 {got} 墩" + ("，做成了" if got >= need else ""),
                f"{them}拿到 {lost} 墩" + ("" if got >= need else "，擋下來了" if lost > 13 - need else f"，再 {14 - need - lost} 墩就擋下"))

    def _bidding(self, cx: float) -> None:
        """叫牌：上面是四家叫過的，下面是可以叫的。"""
        cv, g = self.cv, self.game
        top = 148
        game_art.draw_panel(self, cx - 215, top, 430, 142, "#1d5440", "#133c2d", "#5f9c80")
        for j in range(4):
            p = (j + g.dealer) % 4
            cv.create_text(cx - 150 + j * 100, top + 20, text=f"{br.SEATS[p]}　{NAMES[p]}", fill="#ffe082", font=(FONT, self.fs(11), "bold"))
        cv.create_line(cx - 200, top + 36, cx + 200, top + 36, fill="#3f7d63")
        kept = g.bids[len(g.bids) // 4 * 4 - 12:] if len(g.bids) >= 16 else g.bids     # 最多四排，一次捲掉整排
        for k, (_p, b) in enumerate(kept):
            row, col = divmod(k, 4)
            cv.create_text(cx - 150 + col * 100, top + 52 + row * 23, text=br.bid_text(b), fill="#ffffff" if b else "#9fc2b1",
                           font=(FONT, self.fs(11), "bold" if b else "normal"))
        if g.turn != 0:
            return
        for lv in range(1, 8):
            for st in range(5):
                b = (lv, st)
                game_table.button(self, cx - 215 + st * 68, 304 + (lv - 1) * 36, 62, 31, br.bid_text(b),
                                  (lambda b=b: self.bid(b)) if g.legal_bid(b) else None, size=11.5, ink="#c62828" if st in (1, 2) else "",
                                  **({"tone": game_table.GOLD, "on": True} if self.advice == (b,) else {}))
        game_table.button(self, cx + 131, 304, 84, 45, "Pass", lambda: self.bid(None), tone=game_table.GOLD, on=self.advice in ((), (None,)), size=13)
        hand, long = g.hands[0], max(range(4), key=lambda s: (br.suit_len(g.hands[0], s), s))
        for k, (label, value) in enumerate((("大牌點", str(br.hcp(hand))), ("最長花色", f"{br.STRAINS[long]} {br.suit_len(hand, long)} 張"))):
            cv.create_text(cx + 173, 378 + k * 58, text=label, fill="#c4dccf", font=(FONT, self.fs(9.5)))
            cv.create_text(cx + 173, 400 + k * 58, text=value, fill="#ffffff", font=(FONT, self.fs(14), "bold"))
        if len(g.bids) <= 8:                                 # 蓋在還沒寫到的那兩排上
            self.coach.draw("bid", cx, top + 84)

    def scene_ready(self) -> None:
        """剛出的牌從那一家飛到桌上，手牌自己靠攏。"""
        self.flight.land()
