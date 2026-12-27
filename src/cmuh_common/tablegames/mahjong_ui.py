"""麻將視窗(使用者 2026-12-08；2026-12-27 改成一輪四局)。你坐下方,出牌順序:你 → 右家 → 對家 → 左家。

點手牌打出去;能胡、槓、碰、吃時畫面中間會出現按鈕(不要就按「過」)。快胡時手牌上面會寫等哪些牌;
有人可能快胡了,比較安全的牌下面有一條白線,滑到哪張就說那張危不危險、為什麼(`mahjong_read`)。牌友想牌時點一下桌面就不用等。
一局結束,台數一台一台亮起來(點一下就全部亮),四個人各自在等什麼也翻出來;四局打完比總分。
"""
from __future__ import annotations

import random
from collections.abc import Callable
from datetime import date
from typing import Any, Optional

from .. import cardart, game_art, game_feats, game_options, game_records, game_table
from ..cards.coach import Coach
from ..cards.flight import Flight
from ..cards.talk import Talk
from ..game_window import FONT, ScaledGameWindow
from . import mahjong as mj, mahjong_ai as ai, mahjong_book, mahjong_read as read, mahjong_tai
from .mahjong_round import HANDS, Round

SEAT_W = 184
TW, TH = 52, 72                  # 你的手牌大小
SW, SH = 30, 42                  # 桌上(打出去、吃碰槓)的牌
MIDDLE = 334                     # 桌子中間的高度
AI_DELAY_MS = 360
_FIRST_MS, _EACH_MS = 500, 240   # 胡牌後隔多久開始亮、每一台隔多久
SUIT_COLOR = ("#c62828", "#1565c0", "#2e7d32")
_PALE, _GOLD, _QUIET = "#fbf5e6", "#ffe082", "#c4dccf"
_RISK, _SAFE = "#e08a3c", "#e8efe9"          # 危險的說明、安全的牌下面那條線
FEW = 9                          # 牌牆剩這麼多張以下：數字變橘色
_BUBBLES = {1: (884, 92, True, True), 2: (424, 78, True, False), 3: (236, 92, False, True)}             # 牌友的紙條靠在哪裡
RULES = f"{mj.RULES}\n\n{mahjong_tai.TEXT}\n\n{ai.ABOUT}"


class MahjongWindow(ScaledGameWindow):
    SAVE_FIELDS = ("game", "round")
    SAVE_TYPES = (mj.Game, mj.Meld, Round)
    SAVE_NEW = ("robbing", "again", "win_tile", "round")
    FX_AGAIN = "再來一輪"
    FX_AGAIN_METHOD = "new_round"
    W, H = 1120, 760
    BG = cardart.TABLE
    FELT = True
    TEXT = 1.12
    MORE = True

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="麻將", game_id="mahjong", records_path=records_path)
        self.rng = rng or random.Random()
        self.level = game_options.level(records_path, "mahjong", ai.LEVELS)
        self.button("提示", self.hint)
        self.win.bind("<F2>", lambda _e: self.go_on() if self.game.over else self.new_round())
        self.win.bind("<Return>", lambda _e: self.go_on(), add="+")
        self.hint_tile: Optional[int] = None
        self.reading = False                                         # 正在看胡牌收藏
        self._lit, self._news = 0, ""                                # 台數亮到第幾個、亮完要說的話
        self._new: list[str] = []                                    # 這一局新收藏到的
        self._closed = False                                         # 四局打完，正在看總分
        self.flight, self.talk, self.coach = Flight(self), Talk(self), Coach(self)
        self.warn = game_options.level(records_path, "mahjong_warn", ("on", "off"), "on") == "on"
        self._told_few = self._told_ready = False                    # 這一局說過「牌快沒了」「快胡了」
        self._todo: Callable[[], None] | None = None                 # 正在等的下一步
        self._thrown = self._taken = (self.W / 2, self.H - 60.0)     # 你剛打的、別人剛拿走的那張原來在哪裡
        self._last_taken = -1
        self._spots: dict[int, tuple[float, float]] = {}             # 每個人最後打的那張在桌上哪裡
        self._ends: tuple[Any, list[Any]] = (None, [])               # 一局結束，四個人各差多少
        self._first = self.rng.randrange(mj.PLAYERS)                 # 這一輪誰先當莊
        self.round = Round(self._first)
        self.deal()

    def fill_more(self, menu: Any) -> None:
        self.more.choices("牌友", ai.LEVELS, self.level, self._set_level)
        self.more.choices("危險的牌", {"on": "提醒我", "off": "不用提醒"}, "on" if self.warn else "off", self._set_warn)
        menu.add_command(label="胡牌收藏", command=self.toggle_book)
        menu.add_command(label="重新開始一輪", command=self.new_round)
        menu.add_command(label="規則和台數", command=lambda: self.show_text("麻將規則", RULES))

    def _set_level(self, level: str) -> None:
        self.level = level
        game_options.set_level(self.records_path, "mahjong", level)
        self.say(f"牌友改成{ai.LEVELS[level]}，下一張牌開始。")

    def _set_warn(self, how: str) -> None:
        self.warn = how == "on"
        game_options.set_level(self.records_path, "mahjong_warn", how)
        self.render()

    # ── 不用乾等 ──
    def later(self, ms: int, fn: Callable[[], None]) -> None:
        super().later(ms, fn)
        self._todo = fn

    def cancel(self) -> None:
        super().cancel()
        self._todo = None

    def pause_clock(self, paused: bool) -> None:
        """收起來時牌友也停手，叫回來再接著打。"""
        todo = self._todo
        if todo is None or self._after is None and paused:
            return
        self.cancel()
        self._todo = todo
        if not paused:
            self.later(AI_DELAY_MS, todo)

    def hurry(self) -> None:
        """牌友在想的時候點一下桌面：馬上走下一步。"""
        todo = self._todo
        if todo is not None and self._after is not None and not self.game.over and not self.reading:
            self.cancel()
            todo()

    def toggle_book(self) -> None:
        self.reading = not self.reading
        self.render()

    @property
    def collected(self) -> int:
        """胡牌收藏有幾種。"""
        return len(mahjong_book.load(self.records_path))

    # ── 一輪、一局 ──
    def new_round(self) -> None:
        self._first = (self._first + 1) % mj.PLAYERS                 # 每一輪換人先當莊，圈風也換
        self.round = Round(self._first, (self.round.wind + 1) % 4)
        self.deal()

    def deal(self) -> None:
        self.cancel()
        self.coach.start()
        r = self.round
        self.game = mj.Game(random.Random(self.rng.randrange(1 << 30)), r.dealer, r.wind, r.again)
        if r.number > 1:                                             # 前幾局的分數要留著，還沒出牌就關掉也一樣
            self.touch()
        self.hint_tile, self.reading, self._lit, self._new, self._closed = None, False, 0, [], False
        self.talk.clear()
        self._told_few = self._told_ready = False
        self.render()
        self._next()

    def go_on(self) -> None:
        """一局結束之後：先把台數亮完，再打下一局；四局打完看總分。"""
        if not self.game.over or self.fx.active:
            return
        if self._lit < len(self.game.result_tai):
            self._light_all()
        elif self._closed:
            self.new_round()
        elif self.round.over:
            self._close()
        else:
            self.round.next_hand(self.game)
            self.deal()

    def finished(self) -> bool:
        return self.round.over

    def resumed(self) -> None:
        self.hint_tile, self.reading, self._new, self._closed = None, False, [], False
        r, g = self.round, self.game
        self._lit = len(g.result_tai)
        if not r.changes and (r.dealer, r.wind) != (g.dealer, g.round_wind):
            r = self.round = Round(g.dealer, g.round_wind)           # 舊版的存檔沒有「一輪」：從手上這一局算起
        if g.over and not r.changes:                                 # 舊版停在一局結束：直接開新的一局
            self.deal()
            self.touch()
            return
        self.render()
        self._next()

    def progress_note(self) -> str:
        return f"第 {self.round.number} 局，你 {self.round.score[0]:+d} 分"

    def _next(self) -> None:
        g = self.game
        if g.over:
            self._finish()
            return
        if g.phase == "claim" and g.last_discard is not None:
            who, t = g.last_discard
            if who != 0 and g.claim_options(0):
                if g.robbing:
                    self.say(f"{mj.NAMES[who]}要加槓「{mj.tile_name(t)}」，正好是你等的牌：可以搶槓胡。")
                else:
                    self.say(f"{mj.NAMES[who]}打了「{mj.tile_name(t)}」：要的話按手牌上面的按鈕，不要就按「過」。")
                self.render()
                return
            if any(ai.claim(g, p, self.level) for p in range(1, mj.PLAYERS) if p != who):
                self.later(AI_DELAY_MS, lambda: self.resolve(None))
            else:                                       # 沒有人要：不用等，下一家直接摸牌
                self.resolve(None)
            return
        if g.turn == 0:
            first = not g.discards[0] and not g.melds[0]
            goal = ai.goal(g) if first else ""
            self.say("可以自摸！" if g.can_self_win(0) else f"輪到你：點一張打出去。{goal}" if goal else self._your_turn())
            self.render()
            return
        self.later(AI_DELAY_MS, self._ai_turn)

    def _your_turn(self) -> str:
        """輪到你：有人可能快胡了就多說一句。"""
        g = self.game
        warning = read.warning(g, 0) if self.warn else ""
        if not warning:
            return "輪到你：點一張手牌打出去。"
        known = ai.seen(g, 0)
        safe = any(read.judge(g, 0, t, 4 - known[t])[0] == read.SAFE for t in set(g.hands[0]))
        return f"輪到你。{warning}" + ("有白線的牌比較安全。" if safe else "")

    def _ai_turn(self) -> None:
        g = self.game
        if g.over or g.phase != "discard" or g.turn == 0:
            return
        p = g.turn
        act = ai.turn(g, p, self.level)
        if act[0] == "win":
            g.declare_self_win(g.turn)
        elif act[0] == "kong":
            g.self_kong(g.turn, act[1])
        else:
            g.discard(p, act[1])
            self._chat(p, act[1])
        self.render()
        self._next()

    def _chat(self, p: int, t: int) -> None:
        """牌友打完一張，偶爾說一句。阿急快胡時藏不住；老穩躲牌時會提醒；牌快摸完時有人催一聲。"""
        g, name = self.game, mj.NAMES[p]
        self.talk.passed()
        if name == "阿急" and not self._told_ready and len(g.hands[p]) % 3 == 1 and mj.waits(g.hands[p]):
            self._told_ready = self.talk.say(p, name, "ready", .5)
        elif ai.style(p, self.level).careful and read.near(g, p) and read.judge(g, p, t, 0)[0] == read.SAFE:
            self.talk.say(p, name, "guard", .5)
        elif g.live() <= FEW and not self._told_few:
            self._told_few = self.talk.say(p, name, "few", .6)

    def resolve(self, mine) -> None:
        """大家決定要不要剛打出的牌:電腦自己決定,你的選擇是 mine(None = 過)。"""
        g = self.game
        if g.over or g.phase != "claim" or g.last_discard is None:
            return
        who = g.last_discard[0]
        choices = {p: ai.claim(g, p, self.level) for p in range(1, mj.PLAYERS) if p != who}
        if who != 0:
            choices[0] = mine
        self._last_taken = g.last_discard[1]
        self._taken = self._spots.get(who, self._home(who))
        if 0 in choices and g.claim_options(0):
            self.coach.did()
        taker = g.resolve_claims(choices)
        if taker and not g.over:                                     # 有人吃碰：偶爾得意一下
            self.talk.say(taker, mj.NAMES[taker], "claim", .3)
        self.hint_tile = None
        self.render()
        self._next()

    def discard(self, t: int, x: float = 0) -> None:
        """`x`：點的那張在手牌的哪裡（中心），牌從那裡飛出去。"""
        g = self.game
        self._thrown = x or self.W / 2, self.H - 26 - TH / 2
        if g.over or g.turn != 0 or g.phase != "discard":
            return
        if g.discard(0, t):
            self.coach.did()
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
        if g.over:
            return
        if g.phase == "claim" and g.last_discard and g.last_discard[0] != 0 and g.claim_options(0):
            self.say(ai.claim_advice(g))
        elif g.turn == 0 and g.phase == "discard":
            self.hint_tile, why = ai.advice(g)
            self.render()
            self.say(why)

    # ── 一局結束 ──
    def _finish(self) -> None:
        g, r = self.game, self.round
        if r.settle(g):
            won = g.winner == 0
            res = "win" if won else "loss" if g.loser == 0 or g.winner is not None and g.self_drawn else "draw"
            self._new = mahjong_book.add(self.records_path, g, date.today()) if won else []
            game_records.record(self.records_path, self.game_id, res)
            feats = game_feats.settle(self, res)
            self._news, self._lit = "　".join([self._told(), *feats]), 0
            if g.winner is None:
                p = self.rng.randrange(1, mj.PLAYERS)
                self.talk.say(p, mj.NAMES[p], "draw")
            elif g.winner:
                self.talk.say(g.winner, mj.NAMES[g.winner], "win")
            else:
                near = min((1, 2, 3), key=lambda p: mj.shanten(g.hands[p], len(g.melds[p])))          # 最接近的那一位最可惜
                self.talk.say(near, mj.NAMES[near], "lost")
            if g.result_tai:                                         # 分數等台數亮完再說
                self.say(f"{self._what()}。")
            self.later(_FIRST_MS, self._light)
        self.render()

    def _told(self) -> str:
        """狀態列：這一局怎麼了，接下來按什麼。"""
        r = self.round
        news = f"「{'」「'.join(self._new)}」收進胡牌收藏。" if self._new else ""
        mine = f"你 {r.changes[0]:+d} 分" if r.changes[0] else "你的分數不變"
        return f"{self._what()}，{mine}。{news}按 Enter {'看這一輪的結果' if r.over else f'打第 {r.number + 1} 局'}。"

    def _what(self) -> str:
        g = self.game
        return "流局" if g.winner is None else f"{mj.NAMES[g.winner]}{self._how()}"

    def _how(self) -> str:
        g = self.game
        return "自摸" if g.self_drawn or g.loser is None else f"胡{mj.NAMES[g.loser]}的牌"

    def _light(self) -> None:
        """下一個台數亮起來；全部亮完，按鈕才出來。"""
        tai = self.game.result_tai
        if self._lit < len(tai):
            self._lit += 1
            self.cv.itemconfigure(f"tai{self._lit - 1}", state="normal")
            self.cv.itemconfigure("sum", text=f"{sum(n for _name, n in tai[:self._lit])} 台")
            self.later(_EACH_MS, self._light)
        else:
            self.say(self._news)
            self.render()

    def _light_all(self) -> None:
        self.cancel()
        self._lit = len(self.game.result_tai)
        self.say(self._news)
        self.render()

    def _click(self, e) -> None:
        if self.game.over and self._lit < len(self.game.result_tai) and not self.reading:
            self._light_all()
            return
        x, y = (e.x - self.ox) / self.s, (e.y - self.oy) / self.s
        if not self.fx.active and y < self.H * .7 and not any(box[0] <= x <= box[2] and box[1] <= y <= box[3] for box in self.hits):
            self.hurry()
            return
        super()._click(e)

    def _close(self) -> None:
        """四局打完：總分、和每位牌友的對戰紀錄。"""
        self.cancel()                                                # 還沒走完的「下一個台數」不能蓋掉結果
        r, self._closed, self._lit, self._fx_token = self.round, True, len(self.game.result_tai), self.game
        game_records.meet(self.records_path, {mj.NAMES[p]: (r.score[0], r.score[p]) for p in (1, 2, 3)}, self.game_id)
        self.say("四局打完。按 Enter 再來一輪。")
        self.render()
        result, (first, second) = r.result(), r.places()[:2]
        gap = r.score[first] - r.score[second if first == 0 else 0]
        title = {"win": "這一輪第一名！", "loss": f"{mj.NAMES[first]}拿下第一名", "draw": "並列第一"}[result]
        self.fx.show(result, title=title, detail=f"領先{mj.NAMES[second]} {gap} 分" if result == "win" else f"只差 {gap} 分" if result == "loss" and gap <= 20 else "", delay_ms=900)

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

    def _come(self, key: Any, tag: str, x: float, y: float, w: float, h: float, start: Optional[tuple[float, float]] = None, *,
              flies: bool = False, wait: int = 0) -> None:
        """這張牌（左上角在 x、y）可能是從別的地方來的；新的一局只有手牌會動。"""
        self.flight.put(key, tag, x + w / 2, y + h / 2, w, h, start=start, flies=flies, wait=wait)

    def _home(self, p: int) -> tuple[float, float]:
        """`p` 的手牌大約在哪裡。"""
        return ((self.W / 2, self.H - 60), (self.W - 60, 300), (self.W / 2 + 100, 48), (60, 300))[p]

    def _melds(self, x: float, y: float, p: int, scale: float = .75, wide: float = 9999) -> float:
        """吃碰槓和花牌；超過 `wide` 就換下一排。回傳右邊到哪裡。"""
        g = self.game
        w, h = SW * scale, SH * scale
        left = x
        for i, m in enumerate(g.melds[p]):
            if x > left and x + len(m.tiles) * w > left + wide:
                x, y = left, y + h + 5
            for k, t in enumerate(m.tiles):
                hidden = m.kind == "kong" and not m.open and k in (0, 3)
                self._tile(x, y, t, w, h, back=hidden, tag="" if hidden else f"meld{p}-{i}-{k}")
                if not hidden:
                    taken = m.open and t == self._last_taken and i == len(g.melds[p]) - 1 and k == m.tiles.index(t)
                    self._come(("meld", p, i, k), f"meld{p}-{i}-{k}", x, y, w, h, None if self.flight.dealt else self._taken if taken else self._home(p), flies=taken)
                x += w
            x += 8
        for t in g.flowers[p]:
            if x > left and x + w > left + wide:
                x, y = left, y + h + 5
            self._tile(x, y, t, w, h)
            x += w
        return x

    def _seats(self) -> None:
        """三位牌友：對家的牌排在上面，左右兩家的牌沿著桌邊直排，吃碰槓放在牌的內側。"""
        g, W = self.game, self.W
        near = read.near(g, 0) if self.warn and not g.over else []
        for p in (1, 2, 3):
            n = len(g.hands[p])
            x, y = {1: (W - 28 - SEAT_W, 84), 2: (W / 2 - 262, 26), 3: (28, 84)}[p]
            game_table.seat(self, x, y, SEAT_W, p, mj.NAMES[p], self._post(p) + ("　可能快胡" if p in near else ""), self._score(p), turn=self._turn_of(p),
                            right=p == 1, note_ink=game_table.LOW if p in near else "")
            if p == 2:
                for k in range(n):
                    self._tile(x + SEAT_W + 16 + k * 19, y + 8, None, 18, 27, back=True)
                self._melds(x + SEAT_W + 28 + n * 19, y + 6, p)
            else:
                for k in range(n):
                    self._tile(x + (SEAT_W - 28 if p == 1 else 6), y + 56 + k * 23.5, None, 26, 22, back=True)
                self._melds(x + (28 if p == 1 else 42), y + 58, p, wide=112)

    def _score(self, p: int) -> str:
        """目前的總分；台數還沒亮完時是這一局之前的。"""
        r = self.round
        now = r.score[p] - (r.changes[p] if r.changes and self._lit < len(self.game.result_tai) else 0)
        return f"{now:+d}" if now else "0"

    def _post(self, p: int) -> str:
        """名牌下面那一行：這一局坐哪個風位、是不是莊家。"""
        g = self.game
        return f"{mj.HONOR_NAMES[g.seat_wind(p)]}風" + (("　莊家" + (f"　連 {g.again}" if g.again else "")) if p == g.dealer else "")

    def _turn_of(self, p: int) -> bool:
        g = self.game
        return not g.over and g.turn == p and g.phase == "discard"

    def _middle(self) -> None:
        """桌子中間：第幾圈、還剩幾張，四邊是各家的風位；輪到誰，誰那一邊亮起來。"""
        g, cv, x, y = self.game, self.cv, self.W / 2, MIDDLE
        game_art.draw_panel(self, x - 92, y - 92, 184, 184, "#1c5240", "#123a2c", "#5f9c80")
        cv.create_text(x, y - 13, text=mj.HONOR_NAMES[g.round_wind], fill="#ffe082", font=(FONT, self.fs(28), "bold"))
        cv.create_text(x, y + 25, text=f"剩 {g.live()} 張", fill=game_table.LOW if g.live() <= FEW else "#ffffff",
                       font=(FONT, self.fs(13.5 if g.live() <= FEW else 11.5), "bold"))
        for p, (dx, dy) in enumerate(((0, 73), (73, 0), (0, -73), (-73, 0))):
            on, (w, h) = self._turn_of(p), (76, 22) if dx == 0 else (22, 76)
            game_art.draw_panel(self, x + dx - w / 2, y + dy - h / 2, w, h, *(("#ffd873", "#eda92a", "#a8730f") if on else ("#2a6650", "#235643", "#3f7d63")))
            cv.create_text(x + dx, y + dy, text=mj.HONOR_NAMES[g.seat_wind(p)], fill="#3b2a10" if on else "#cfe5d9",
                           font=(FONT, self.fs(11), "bold"))

    def _outcome(self) -> None:
        """一局結束：胡的人的牌、一台一台的台數、四個人的增減和現在的總分。"""
        g, r, cv = self.game, self.round, self.cv
        x, w, h = self.W / 2, 640, 372
        y = MIDDLE - h / 2 - 8
        game_art.draw_panel(self, x - w / 2, y, w, h, "#1c5240", "#123a2c", "#d8b45a")
        if g.winner is None:
            cv.create_text(x, y + 72, text="流局", fill=_GOLD, font=(FONT, self.fs(20), "bold"))
            cv.create_text(x, y + 112, text="牌摸完了，沒有人胡。", fill=_QUIET, font=(FONT, self.fs(11)))
        else:
            self._won(g.winner, x, y, w)
        cv.create_line(x - w / 2 + 28, y + 192, x + w / 2 - 28, y + 192, fill="#3f7d63")
        ready = self._lit >= len(g.result_tai)
        for p in range(mj.PLAYERS):
            at, change = x + (p - 1.5) * 146, r.changes[p] if r.changes else g.scores[p]
            cv.create_text(at, y + 212, text=f"{mj.NAMES[p]}　{self._score(p) if ready else ''}", fill=_PALE, font=(FONT, self.fs(11)))
            cv.create_text(at, y + 236, text=f"{change:+d}" if change and ready else "—", fill=_GOLD if change > 0 else "#f0a493" if change else _QUIET,
                           font=(FONT, self.fs(13), "bold"))
        for p, (note, tiles) in enumerate(self._how_far()):
            at = x + (p - 1.5) * 146
            words = f"聽{'' if tiles else note}" if note.startswith("聽") else note
            left = at - (len(tiles[:4]) * 19 + 20) / 2 if tiles else at
            cv.create_text(left if tiles else at, y + 268, text=words, anchor="w" if tiles else "center", fill=_QUIET, font=(FONT, self.fs(9.5)))
            for k, t in enumerate(tiles[:4]):
                self._tile(left + 20 + k * 19, y + 256, t, 18, 25)
        if ready:
            told = self._look_back()
            if told:
                cv.create_text(x, y + 300, text=told, fill="#dfeae2", font=(FONT, self.fs(10)))
            game_table.button(self, x - 92, y + h - 54, 184, 40, "這一輪的結果" if r.over else f"第 {r.number + 1} 局", self.go_on, tone=game_table.GOLD, on=True, size=12.5)

    def _how_far(self) -> list[tuple[str, list[int]]]:
        """一局結束，四個人各在等什麼：（「聽」或「差幾步」, 等的牌）。胡的人是空的。"""
        g = self.game
        if self._ends[0] is not g:
            rows: list[tuple[str, list[int]]] = []
            for p in range(mj.PLAYERS):
                hand = g.hands[p]
                if p == g.winner or len(hand) % 3 != 1:
                    rows.append(("", []))
                    continue
                waits = mj.waits(hand)
                rows.append(("聽", waits) if waits else (f"差 {max(1, mj.shanten(hand, len(g.melds[p])))} 步", []))
            self._ends = g, rows
        return self._ends[1]

    def _look_back(self) -> str:
        """這一局對你來說的關鍵，一句話：放槍時看不看得出來；聽牌沒胡到時，你等的牌還有幾張在牌牆裡。"""
        g, waits = self.game, self._how_far()[0][1]
        if g.loser == 0 and g.winner is not None and g.win_tile is not None:
            name, tile = mj.NAMES[g.winner], mj.tile_name(g.win_tile)
            if g.winner in read.near(g, 0):
                laid = sum(m.open for m in g.melds[g.winner])
                return f"{name}胡你打的「{tile}」。{name}{f'已經吃碰 {laid} 組' if laid >= 2 else '很久沒有動靜'}，這時候要小心一點。"
            return f"{name}胡你打的「{tile}」。{name}吃碰不多，桌上看不太出來。"
        if waits and g.winner != 0:
            left = sum(t in waits for t in g.wall)
            return f"你也聽牌了，等的牌還有 {left} 張在牌牆裡，差一點。" if left else "你也聽牌了，不過等的牌都不在牌牆裡了。"
        return ""

    def _won(self, winner: int, x: float, y: float, w: float) -> None:
        g, cv = self.game, self.cv
        game_table.portrait(self, x - w / 2 + 26, y + 16, winner, 40)
        cv.create_text(x - w / 2 + 78, y + 36, text=f"{mj.NAMES[winner]}{self._how()}", anchor="w", fill=_PALE, font=(FONT, self.fs(14), "bold"))
        cv.create_text(x + w / 2 - 28, y + 36, text=f"{sum(n for _name, n in g.result_tai[:self._lit])} 台", anchor="e", fill=_GOLD, font=(FONT, self.fs(20), "bold"), tags="sum")
        hand = sorted(g.hands[winner])
        if g.win_tile in hand:                                       # 胡的那張放最後，亮起來
            hand.remove(g.win_tile)
            hand.append(g.win_tile)
        groups = [hand, *(m.tiles for m in g.melds[winner])]
        wide = min(SW, (w - 56 - 10 * len(groups)) / max(1, sum(map(len, groups))))
        left = x - (sum(map(len, groups)) * wide + 10 * (len(groups) - 1)) / 2
        for n, tiles in enumerate(groups):
            for k, t in enumerate(tiles):
                self._tile(left, y + 66, t, wide, wide * SH / SW, glow=n == 0 and k == len(hand) - 1 and t == g.win_tile)
                left += wide
            left += 10
        self._tags(x, y + 124, w - 56)

    def _tags(self, x: float, y: float, wide: float) -> None:
        """台數排成一顆一顆，置中，放不下就換行；還沒亮到的先藏著。"""
        tai, cv = self.game.result_tai, self.cv
        if not tai:
            cv.create_text(x, y + 14, text="沒有台，只算底分", fill=_QUIET, font=(FONT, self.fs(11)))
        sizes = [30 + 17 * len(name) + 12 * len(str(n)) for name, n in tai]
        lines: list[list[int]] = [[]]
        for k, size in enumerate(sizes):
            if lines[-1] and sum(sizes[i] + 8 for i in lines[-1]) + size > wide:
                lines.append([])
            lines[-1].append(k)
        for row, line in enumerate(lines):
            left = x - (sum(sizes[k] + 8 for k in line) - 8) / 2
            for k in line:
                (name, n), before = tai[k], set(cv.find_all())
                new = name in self._new
                game_art.draw_panel(self, left, y + row * 32, sizes[k], 27, *(("#ffd873", "#eda92a", "#a8730f") if new else ("#2a6650", "#235643", "#5f9c80")))
                cv.create_text(left + sizes[k] / 2, y + row * 32 + 13.5, text=f"{name} {n}", fill="#3b2a10" if new else _PALE, font=(FONT, self.fs(10.5), "bold"))
                for item in set(cv.find_all()) - before:
                    cv.itemconfigure(item, tags=f"tai{k}", state="normal" if k < self._lit else "hidden")
                left += sizes[k] + 8

    def _standings(self) -> None:
        """四局打完的總分表。"""
        r, met = self.round, game_records.met(self.records_path, self.game_id)
        rows = [game_table.Standing(p, mj.NAMES[p], "" if p == 0 else "對你 {1} 勝 {0} 負".format(*met.get(mj.NAMES[p], (0, 0))), r.changes[p], r.score[p]) for p in r.places()]
        game_table.standings(self, self.W / 2, 136, "四局打完", rows, last="末局")

    # ── 聽牌 ──
    def _waiting(self, hand: list[int], tag: str = "", state: str = "normal") -> bool:
        """手牌上面那一條：等哪幾種牌、各剩幾張、胡了至少幾台。沒有聽牌就不畫。標籤 `tag` 可以疊加別的說明。"""
        waits = mj.waits(hand)
        if not waits:
            return False
        g, cv, before = self.game, self.cv, set(self.cv.find_all())
        known = ai.seen(g, 0)
        shown = waits[:6]
        each = 118
        wide = 58 + each * len(shown) + (44 if len(waits) > 6 else 0)
        x, y = self.W / 2 - wide / 2, self.H - TH - 26 - 94
        game_table.lane(self, x, y, wide, 30)
        cv.create_text(x + 16, y + 15, text="聽", anchor="w", fill=_GOLD, font=(FONT, self.fs(12.5), "bold"))
        for k, t in enumerate(shown):
            at = x + 46 + k * each
            self._tile(at, y + 2, t, 18, 25)
            cv.create_text(at + 24, y + 15, text=f"剩{4 - known[t]}張 {mahjong_tai.at_least(g, 0, hand, t)}台", anchor="w", fill=_PALE, font=(FONT, self.fs(9.5)))
        if len(waits) > 6:
            cv.create_text(x + wide - 12, y + 15, text=f"共{len(waits)}種", anchor="e", fill=_QUIET, font=(FONT, self.fs(9.5)))
        if tag:
            for item in set(cv.find_all()) - before:
                cv.itemconfigure(item, tags=tag, state=state)
        return True

    def _danger(self, t: int, why: str, up: bool, tag: str, risky: bool) -> None:
        """滑到一張牌時的一句話：安不安全、為什麼。`up`：下面那條已經寫了聽什麼，往上放一排。"""
        cv, before = self.cv, set(self.cv.find_all())
        words = cv.create_text(self.W / 2, 0, text=why, fill="#ffd9a8" if risky else _PALE, font=(FONT, self.fs(10.5)))
        x1, _y1, x2, _y2 = cv.bbox(words)
        w, y = (x2 - x1) / self.s + 36, self.H - TH - 26 - 94 - (36 if up else 0)
        game_art.draw_panel(self, self.W / 2 - w / 2, y, w, 30, "#24332d", "#1b2823", _RISK if risky else "#5f9c80")
        cv.coords(words, self.W / 2, y + 15)
        cv.tag_raise(words)
        for item in set(cv.find_all()) - before:
            cv.itemconfigure(item, tags=tag, state="hidden")

    def render_scene(self) -> None:
        g, W, H = self.game, self.W, self.H
        if self.reading:
            mahjong_book.draw(self)
            return
        self.flight.begin(g)
        self.coach.clear()
        self.cv.create_text(30, 38, text=f"第 {self.round.number} 局", anchor="w", fill=_PALE, font=(FONT, self.fs(12), "bold"))
        self.cv.create_text(30, 60, text=f"{mj.HONOR_NAMES[g.round_wind]}風圈，一輪 {HANDS} 局", anchor="w", fill="#c6d6c9", font=(FONT, self.fs(9)))
        self._middle()
        # 各家打出去的牌圍在中間四邊：上下每排 8 張、左右每排 6 張
        areas = {0: (W / 2 - 120, MIDDLE + 108, 8), 1: (W / 2 + 108 + 28, MIDDLE - 2 * SH, 6), 2: (W / 2 - 120, MIDDLE - 108 - 3 * SH, 8),
                 3: (W / 2 - 108 - 28 - 6 * SW, MIDDLE - 2 * SH, 6)}
        last = g.last_discard
        for p, (ax, ay, per) in areas.items():
            for k, t in enumerate(g.discards[p]):
                x, y = ax + (k % per) * SW, ay + (k // per) * SH
                glow = last is not None and not g.robbing and last[0] == p and k == len(g.discards[p]) - 1
                self._tile(x, y, t, SW, SH, glow=glow, tag=f"out{p}-{k}")
                self._come(("out", p, k), f"out{p}-{k}", x, y, SW, SH, None if self.flight.dealt else self._thrown if p == 0 else self._home(p), flies=True)
                self._spots[p] = x + SW / 2, y + SH / 2
        self._seats()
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
        ready = {c.tile for c in ai.choices(g, 0) if c.shanten == 0} if my_turn else set()        # 打出去就聽牌的
        known = ai.seen(g, 0)
        told = {t: read.judge(g, 0, t, 4 - known[t]) for t in set(g.hands[0])} if my_turn and self.warn and read.near(g, 0) else {}
        count: dict[int, int] = {}
        for k, (x, t) in enumerate(row):
            count[t] = count.get(t, -1) + 1
            self._tile(x, top, t, glow=t == self.hint_tile, cb=(lambda t=t, x=x: self.discard(t, x + TW / 2)) if my_turn else None, tag=f"hand{k}")
            start = (W / 2, MIDDLE + 60) if self.flight.dealt else (x + TW / 2, top + TH / 2 - 26)
            self._come(("hand", t, count[t]), f"hand{k}", x, top, TW, TH, start, wait=k * 22 if self.flight.dealt else 0)
            if t in ready:
                self.cv.create_oval(x + TW / 2 - 4, top + TH + 5, x + TW / 2 + 4, top + TH + 13, fill="#e9bc62", outline="")
            elif told and told[t][0] == read.SAFE:
                self.cv.create_line(x + 14, top + TH + 6, x + TW - 14, top + TH + 6, fill=_SAFE, width=max(2, 3 * self.s), capstyle="round")
            if my_turn:
                self.hover.lift(self.hits[-1][:4], f"hand{k}", f"wait{t}" if t in ready or told else "")
        for t in ready:                                              # 滑鼠移到那張才看得到
            self._waiting([x for i, x in enumerate(g.hands[0]) if i != g.hands[0].index(t)], f"wait{t}", "hidden")
        for t, (level, why) in told.items():
            self._danger(t, why, t in ready, f"wait{t}", level == read.RISKY)
        asked = g.phase == "claim" and bool(g.claim_options(0))     # 正在問要不要：那裡要放按鈕
        if not (my_turn or g.over or asked) and len(g.hands[0]) % 3 == 1:
            self._waiting(g.hands[0])
        game_table.seat(self, 28, top - 62, SEAT_W, 0, "你", self._post(0), self._score(0), turn=my_turn)
        self._actions(my_turn, self._melds(28 + SEAT_W + 18, top - 54, 0))
        if (my_turn and not ready and not told or asked) and len(g.discards[0]) <= 16:
            self.coach.draw("claim" if asked else "throw", W / 2, top - 126)
        if self._closed:
            self._standings()
        elif g.over:
            self._outcome()
        self.talk.draw(_BUBBLES, stay=g.over)

    def _actions(self, my_turn: bool, melds_end: float) -> None:
        """自摸、槓、胡、碰、吃、過。放在手牌右上方；會碰到吃碰槓的牌（到 `melds_end`）時，前面幾顆移到上面一排。"""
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
                    todo.append(("槓" if o == "kong" else "碰", 74, lambda o=o: self.resolve(o), gold))
                else:
                    label = "吃 " + "".join(mj.NUM_CN[v % 9] for v in sorted((o[1], o[2], taken))) + mj.SUIT_NAMES[taken // 9]
                    todo.append((label, 118, lambda o=o: self.resolve(o), gold))
            if todo:
                todo.append(("過", 84, lambda: self.resolve(None), game_table.WOOD))
        x, y = self.W - 28.0, self.H - TH - 90
        for text, w, command, tone in reversed(todo):
            if x - w < melds_end + 12:
                x, y = self.W - 28.0, y - 52
                melds_end = 0
            x -= w
            game_table.button(self, x, y, w, 46, text, command, tone=tone, on=text != "過", size=13)
            x -= 12

    def scene_ready(self) -> None:
        """剛打出來的牌從那一家飛到桌上，手牌自己靠攏。"""
        if not self.reading:
            self.flight.land()
