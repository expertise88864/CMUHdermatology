# -*- coding: utf-8 -*-
"""撲克牌桌視窗(大老二、撿紅點、牌七 共用;使用者 2026-12-08)。

你坐下方,電腦坐右家、對家、左家(出牌順序:你 → 右家 → 對家 → 左家)。
畫面用 960×640 的基準座標畫,再依畫布實際大小等比例放大並置中;可以拉大視窗或全螢幕(F11)。Esc 馬上收起。
電腦每一步間隔約半秒,看得到牠們出了什麼。大老二可以打三局一場(`match.py`、`match_ui.py`)。一局結束記進「我的戰績」(settings/game_records.json)。
"""
from __future__ import annotations

import logging
import math
import random
import time
from typing import Any, Callable, Optional

from .. import cardart, game_feats, game_motion, game_options, game_table
from ..game_saves import Resumable
from ..game_window import keep_buttons, redraw_on_resize
from . import bigtwo, pickred, players, sevens
from .coach import Coach
from .deck import Card
from .flight import Flight
from .match import RULES as MATCH_RULES, Match
from .match_ui import Rounds

FONT = "Microsoft JhengHei UI"
W, H = 960, 640
SEAT_W = 180
CW, CH = 74, 105                     # 牌的大小(基準座標)
HAND_SIZE = {"bigtwo": 1.24, "pickred": 1.1, "sevens": 1.1}          # 自己的手牌大一點
BACK = .54                           # 別人的牌
TILT = .9                            # 手牌攤成扇形：每張差幾度
AI_DELAY_MS = 470                    # 看一手牌的時間；有人過就短一點，出大牌多留一下
PASS_PACE, BIG_PACE = .55, 1.5
SLOW = {"pickred": 1.7}              # 撿紅點一次有兩件事（出一張、翻一張），要看得完
LOOK_MS = 500                        # 一局剛結束，這段時間的 Enter 不算：多按一下不會把比分表跳過去
WORDS = 210                          # 說明至少留這麼寬，視窗最窄時不會折成四行
HURRY = .15                          # 牌七按了「剩下的自動打完」：打快一點
LEFTOVER = 5                         # 剩這麼多張以下、又沒有牌能出，才有那個按鈕
AUTO_PASS_MS, AGAIN_MS = 650, 350    # 沒有牌能壓：讓你看清楚桌上那手才幫你過；接連第二次起快一點
ROUNDS = {"match": "三局一場", "single": "單局"}
SEAT_NAMES = ("你", *(friend.name for friend in players.FRIENDS))
GAMES = {"bigtwo": (bigtwo, "大老二"), "pickred": (pickred, "撿紅點"), "sevens": (sevens, "牌七")}
FELT = (cardart.TABLE, "#3b7461")


class CardTableWindow(Resumable):
    def __init__(self, root, *, game_id: str, records_path: str, rng: Optional[random.Random] = None) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.root = root
        self.game_id = game_id
        self.mod, self.title = GAMES[game_id]
        self.SAVE_TYPES = (Card, self.mod.Game, Match)      # 三種遊戲的引擎都叫 Game，只能放自己的
        if game_id == "bigtwo":
            self.SAVE_FIELDS, self.SAVE_NEW = ("game", "match"), ("match", "out")
        self.records_path = records_path
        self.rng = rng or random.Random()
        self.win = tk.Toplevel(root)
        self.win.title(self.title)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.minsize(1, 1)                   # 下面依螢幕縮放再設一次
        self.kd = game_table.screen_scale(self.win)
        self.s, self.ox, self.oy = self.kd, 0.0, 0.0
        # 按鈕列先排在最下面,畫布再填滿剩下的空間:視窗縮小時按鈕不會被擠掉(外審第 1 輪)。
        # 說明太長會折行,不會把「過」擠出視窗(外審第 2 輪)
        self.win.minsize(int(560 * self.kd), int(420 * self.kd))
        self.msg, self.foot = game_table.foot_bar(self.win, self.kd, game_table.foot_shade(FELT[0], True), one_line=True)
        self.cv = tk.Canvas(self.win, width=int(W * self.kd), height=int(H * self.kd), highlightthickness=0,
                            bd=0, bg=FELT[0])
        self.cv.pack(fill="both", expand=True)
        redraw_on_resize(self.cv, self.render)
        self.cv.bind("<Button-1>", self._click)
        self.more: Any = None
        for text, cmd in (("收起", self.hide), ("更多", None), ("提示", self.hint)) + (
                (("過", self.pass_turn), ("出牌", self.play_selected)) if game_id == "bigtwo" else ()):
            if cmd is None:
                self.more = game_table.More(self.win, self.foot, self._fill_more)
                continue
            ttk.Button(self.foot, text=text, command=cmd, width=10 if text == "出牌" else 6,
                       style=game_table.foot_style(self.foot, "Primary.TButton" if text == "出牌" else "TButton")).pack(side="right", padx=(0, 6))
        keep_buttons(self.foot)
        if game_id == "bigtwo":
            least, tall = self.win.minsize()
            self.win.minsize(max(least, min(self.win.winfo_screenwidth(), sum(part.winfo_reqwidth() + 6 for part in self.foot.winfo_children()) + int((WORDS + 60) * self.kd))), tall)
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.win.bind("<F11>", lambda _e: self.toggle_fullscreen())
        self.win.bind("<Escape>", lambda _e: self.hide())        # 有人靠近時馬上收起來；離開全螢幕按 F11
        self.win.bind("<Return>", lambda _e: self._enter())
        self.level = game_options.level(records_path, game_id, players.levels(game_id))
        self.mode = game_options.level(records_path, "bigtwo_mode", ROUNDS, "match") if game_id == "bigtwo" else "single"
        self.auto_pass = game_options.level(records_path, "bigtwo_pass", ("auto", "ask"), "auto") == "auto"
        self.match: Optional[Match] = None               # 大老二三局一場；單局和其他遊戲是 None
        self.rounds = Rounds(self)
        self._pace = 1.0
        self._over_at = 0.0                              # 這一局什麼時候結束的
        self._skips = 0                                  # 連著幫你過了幾次
        self._rush = False                               # 牌七：剩下的自動打完
        self.coach = Coach(self)
        self._starter = self.rng.randrange(4)        # 撿紅點：先出的人吃虧，所以每局換人先出
        self._after = None
        self.game: Any = None                 # bigtwo.Game / pickred.Game / sevens.Game
        self.selected: set = set()
        self.hits: list = []                  # (x1, y1, x2, y2, 種類, 物件) 基準座標
        self.recorded = False
        self.hint_cards: set = set()
        self.prompt = ""                      # 這一步專用的提示(選桌牌、建議);換手或出牌後清掉
        from ..game_fx import ResultFx        # 一局結束的勝負演出(使用者 2026-12-09)
        self.fx = ResultFx(self.win, self.cv, on_again=self.new_game, again_text="再來一局")
        self.hover, self.slide = game_table.Hover(self), game_table.Slide(self)
        self.hover.keys()
        self.flight = Flight(self)
        self._shown: tuple[Any, int] = (None, 0)     # 上次畫的是哪一局、輪到誰
        self.new_game()

    def _fill_more(self, menu: Any) -> None:
        more = self.more
        menu.add_command(label="新的一場" if self.match else "新局", accelerator="F2", command=self.new_game)
        menu.add_command(label="規則", command=self.show_rules)
        menu.add_command(label="離開全螢幕" if self.fullscreen else "全螢幕", accelerator="F11", command=self.toggle_fullscreen)
        menu.add_separator()
        more.choices("牌友", players.levels(self.game_id), self.level, self._set_level)
        if self.game_id == "bigtwo":
            more.choices("打法", ROUNDS, self.mode, self._set_mode)
            more.choices("沒有牌能壓時", {"auto": "自動過", "ask": "自己按"}, "auto" if self.auto_pass else "ask", self._set_pass)

    def _set_mode(self, mode: str) -> None:
        """換打法就重新開始。"""
        if mode != self.mode:
            self.mode = mode
            game_options.set_level(self.records_path, "bigtwo_mode", mode)
            self.new_game()

    def _set_pass(self, how: str) -> None:
        self.auto_pass = how == "auto"
        game_options.set_level(self.records_path, "bigtwo_pass", how)
        self.render()

    def _set_level(self, level: str) -> None:
        self.level = level
        game_options.set_level(self.records_path, self.game_id, level)
        self._say(f"牌友換成「{players.LEVELS[level]}」，從下一手開始。")

    # ── 視窗 ──
    def exists(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except Exception:  # noqa: BLE001
            return False

    def stop_turn(self) -> None:
        self._cancel()
        self.fx.dismiss()

    def pause_clock(self, paused: bool) -> None:
        """收起來時牌友也停手，叫回來再接著打：不會回來才發現已經輸了。"""
        self._cancel()
        if not paused:
            self._schedule_ai()

    def resumed(self) -> None:
        self.selected, self.hint_cards, self.prompt, self.recorded = set(), set(), "", False
        self.render()
        self._schedule_ai()

    def finished(self) -> bool:
        return self.game.over and (self.match is None or self.match.over)          # 三局之間收起來也要留著

    def progress_note(self) -> str:
        if self.match is not None:
            return f"第 {self.match.number} 局，你 {self.match.score[0]:+d} 分"
        return f"你還有 {len(self.game.hands[0])} 張牌"

    def close(self) -> None:
        self._cancel()
        self.fx.dismiss()
        self.win.destroy()

    @property
    def fullscreen(self) -> bool:
        try:
            return bool(self.win.attributes("-fullscreen"))
        except Exception:  # noqa: BLE001
            return False

    def toggle_fullscreen(self, on: Optional[bool] = None) -> None:
        on = (not self.fullscreen) if on is None else on
        try:
            self.win.attributes("-fullscreen", on)
        except Exception:  # noqa: BLE001
            pass

    def show_rules(self) -> None:
        from tkinter import messagebox
        messagebox.showinfo(f"{self.title}規則", f"{self.mod.RULES}\n\n{MATCH_RULES + chr(10) * 2 if self.match else ''}{players.about(self.game_id)}", parent=self.win)

    def _cancel(self) -> None:
        if self._after is not None:
            try:
                self.win.after_cancel(self._after)
            except Exception:  # noqa: BLE001
                pass
            self._after = None

    # ── 對局 ──
    def new_game(self) -> None:
        self.match = Match() if self.mode == "match" else None
        self.fx.again_text = "再來一場" if self.match else "再來一局"
        self.deal()

    def deal(self) -> None:
        """發一局新的牌；三局一場的分數不動。"""
        self._cancel()
        self.coach.start()
        self.rounds.deal()
        self.fx.dismiss()
        self.game = self.mod.Game(rng=random.Random(self.rng.randrange(1 << 30)))
        self._pace, self._rush, self._over_at, self._skips = 1.0, False, 0.0, 0
        if self.game_id == "pickred":
            self._starter = (self._starter + 1) % 4
            self.game.turn = self._starter
        self.selected = set()
        self.hint_cards = set()
        self.prompt = ""
        self.recorded = False
        self.render()
        self._schedule_ai()

    def _say(self, text: str) -> None:
        self.msg.configure(text=text)

    def _schedule_ai(self) -> None:
        g = self.game
        if g is None or g.over or g.turn == 0:
            self._after_turn()
            if self._rush and g is not None and not g.over:
                self._cancel()
                self._after = self.win.after(round(AI_DELAY_MS * HURRY), self._play_rest)
            return
        self._cancel()
        self._after = self.win.after(round(AI_DELAY_MS * (HURRY if self._rush else self._pace * SLOW.get(self.game_id, 1.0))), self._ai_step)

    def hurry(self) -> None:
        """牌友在想的時候點一下桌面：馬上出。"""
        if self._after is not None and self.game is not None and not self.game.over and self.game.turn != 0:
            self._cancel()
            self._ai_step()

    def _ai_step(self) -> None:
        self._after = None
        g = self.game
        if g is None or g.over or g.turn == 0:
            return
        try:
            who = g.turn
            if self.match is not None and self.rounds.think(who):
                self.render()
                self._schedule_ai()
                return
            players.move(g, who, self.level, self.rng)
            if self.game_id == "bigtwo":
                self.rounds.moved(who)
        except Exception:  # noqa: BLE001
            logging.warning("[%s] 電腦出牌失敗", self.title, exc_info=True)
            return
        if isinstance(g, bigtwo.Game):
            cards = g.log[-1][1]
            self._pace = PASS_PACE if cards is None else BIG_PACE if len(cards) == 5 or cards[-1].rank == 2 else 1.0
            if 0 in g.out:
                self._pace *= .6                                  # 你收手了：剩下的打快一點
        self.render()
        self._schedule_ai()

    def _after_turn(self) -> None:
        """輪到你或結束時:更新提示文字、結束就記戰績。"""
        g = self.game
        if g is None:
            return
        if g.over and not self._over_at:
            self._over_at = time.monotonic()
        if g.over and self.match is not None:
            self.prompt = ""
            self.rounds.finish()
            return
        if g.over:
            result = self.result()
            text = {"win": "你贏了！", "loss": "這局輸了，再來一局？", "draw": "平手！"}[result]
            if self.game_id != "bigtwo":
                best = "、".join(SEAT_NAMES[p] for p in g.winners())
                text = f"{'蓋的點數' if self.game_id == 'sevens' else '紅色牌的分數'}{'最少' if self.game_id == 'sevens' else '最多'}的人贏：{best}。"
            self._say(text + "（F2 新局）")
            self.prompt = ""
            if not self.recorded:
                self.recorded = True
                streak, feats = 0, game_feats.settle(self, result)
                try:
                    from .. import game_records
                    if game_records.record(self.records_path, self.game_id, result):
                        streak = game_records.streak(self.records_path, self.game_id)
                except Exception:  # noqa: BLE001
                    logging.warning("[%s] 記戰績失敗", self.title, exc_info=True)
                titles = {"bigtwo": {"win": "出完了！"}, "pickred": {"win": "你撿最多！"}, "sevens": {"win": "你蓋最少！"}}
                detail = (self._scores() if self.game_id != "bigtwo"
                          else self.rounds.story() or ("" if result == "win" else f"{SEAT_NAMES[g.winner]}先出完了"))
                self.fx.show(result, title=titles[self.game_id].get(result, ""), detail=detail,
                             badges=([f"連勝 ×{streak}"] if result == "win" and streak >= 2 else []) + feats)
            return
        if g.turn != 0:                                         # 電腦的回合:不要叫你出牌(外審第 1 輪)
            self.prompt = ""
            self._say(f"{SEAT_NAMES[g.turn]}出牌中…{'點一下桌面可以快一點。' if self.coach.on else ''}")
            return
        if self._must_pass():
            self._say("沒有能壓的牌，幫你過。")
            self._cancel()
            self._after = self.win.after(AGAIN_MS if self._skips else AUTO_PASS_MS, self._pass_for_you)
            return
        if self.prompt:                                         # 選桌牌、提示:重畫後保留
            self._say(self.prompt)
            return
        if self.game_id == "bigtwo":
            if self.match is not None and self.rounds.asking():
                self._say(self.rounds.asking())
            elif self.rounds.careful():
                self._say(self.rounds.careful())
            elif g.first:
                self._say("你有梅花 3，第一手要包含它。點牌選取，按「出牌」（或 Enter）。")
            elif g.last is None:
                self._say("輪到你自由出牌。")
            else:
                self._say(self._beat())
        elif self.game_id == "sevens":
            self._say("輪到你：點一張發亮的牌出牌。" if g.options(0) else "沒有牌能出：點一張要蓋起來的牌。")
        else:
            self._say("輪到你：點一張手牌（能配對就撿走，配不到就放到桌上）。")

    def _scores(self) -> str:
        """撿紅點、牌七的結果：由好到壞排，第一行寫怎樣算贏。"""
        g, low = self.game, self.game_id == "sevens"
        places = sorted(range(4), key=lambda p: g.score(p) if low else -g.score(p))
        return f"{'蓋的點數最少的贏' if low else '紅色牌分數最多的贏'}\n" + "　".join(f"{SEAT_NAMES[p]} {g.score(p)}" for p in places)

    def _beat(self) -> str:
        """輪到你：要出什麼才壓得過桌上那一手。"""
        cards, _who, (kind, _key) = self.game.last
        top = max(cards, key=bigtwo.value)
        what = (f"出一張比 {top} 大的" if kind == "single" else f"出比 {top} 大的對子" if kind == "pair"
                else f"出五張，要比桌上的{bigtwo.KIND_NAME[kind]}大")
        return f"輪到你：{what}，或按「過」。"

    def _must_pass(self) -> bool:
        """大老二：輪到你、桌上有牌、手上沒有一手壓得過，也沒有收手可以選。"""
        g = self.game
        return (self.game_id == "bigtwo" and self.auto_pass and g.turn == 0 and g.can_pass(0) and not g.options(0)
                and not (self.match is not None and self.match.can_fold(g, 0)))

    def _pass_for_you(self) -> None:
        self._after = None
        if self._must_pass():
            skips = self._skips + 1
            self.pass_turn()
            self._skips = skips

    def result(self) -> str:
        g = self.game
        if self.game_id == "bigtwo":
            return "win" if g.winner == 0 else "loss"
        ws = g.winners()
        if ws == [0]:
            return "win"
        return "draw" if 0 in ws else "loss"

    # ── 操作 ──
    def _click(self, e) -> None:
        if self.fx.click(e.x, e.y):                # 勝負演出在畫面上:先給它
            return
        x, y = (e.x - self.ox) / self.s, (e.y - self.oy) / self.s
        for x1, y1, x2, y2, kind, obj in reversed(self.hits):
            if x1 <= x <= x2 and y1 <= y <= y2:
                if kind == "do":
                    obj()
                else:
                    self.click_item(kind, obj)
                return
        if y < H * .62:
            self.hurry()

    def hit(self, x1: float, y1: float, x2: float, y2: float, command: Callable[[], None]) -> None:
        """畫布上的按鈕。"""
        self.hits.append((x1, y1, x2, y2, "do", command))

    def click_item(self, kind: str, obj) -> None:
        g = self.game
        if g is None or g.over or g.turn != 0:
            return
        self.touch()
        self.hint_cards = set()
        if kind == "hand":
            if self.game_id == "bigtwo":
                self.selected ^= {obj}
                self.prompt = ""
                self.render()
            elif self.game_id == "sevens":
                ok = g.play(0, obj) if g.options(0) else g.cover(0, obj)
                if not ok:
                    self._say("這張現在不能出，請出發亮的牌。")
                    return
                self._done()
            else:
                ts = g.targets(obj)
                if len(ts) <= 1:
                    g.play(0, obj, ts[0] if ts else None, name="你")
                    self.selected = set()
                    self._done()
                else:
                    self.selected = {obj}
                    self.prompt = "桌上有好幾張可以配：點要撿的那一張（發亮的）。"
                    self.render()
        elif kind == "table" and self.game_id == "pickred" and self.selected:
            c = next(iter(self.selected))
            if g.play(0, c, obj, name="你"):
                self.selected = set()
                self._done()

    # ── 牌七：剩下的自動打完 ──
    def nearly_done(self) -> bool:
        """牌七：輪到你、沒有牌能出，手上也沒幾張了：接下來多半只能一張一張蓋，可以交給提示的打法。"""
        g = self.game
        return self.game_id == "sevens" and not g.over and g.turn == 0 and not self._rush and 0 < len(g.hands[0]) <= LEFTOVER and not g.options(0)

    def finish_hand(self) -> None:
        if self.nearly_done():
            self.touch()
            self._rush = True
            self._play_rest()

    def _play_rest(self) -> None:
        self._after = None
        g = self.game
        if self._rush and not g.over and g.turn == 0 and g.hands[0]:
            card, cover = g.suggest(0)
            (g.cover if cover else g.play)(0, card)
            self._done()

    def _enter(self) -> None:
        if not (self.game.over and self._over_at and (time.monotonic() - self._over_at) * 1000 < LOOK_MS):
            self.play_selected()

    def play_selected(self) -> None:
        g = self.game
        if self.match is not None and g.over:                   # Enter：接著打下一局
            self.fx.dismiss()
            self.rounds.next()
            return
        if self.game_id != "bigtwo" or g is None or g.over or g.turn != 0:
            return
        if not g.play(0, sorted(self.selected, key=bigtwo.value)):
            self._say(bigtwo.why_not(g, self.selected))
            for k, c in enumerate(g.hands[0]):
                if c in self.selected:
                    game_motion.of(self).nudge(f"hand{k}")
            return
        self.selected = set()
        self._done()

    def pass_turn(self) -> None:
        g = self.game
        if self.game_id != "bigtwo" or g is None or g.over or g.turn != 0:
            return
        self.touch()
        if not g.pass_turn(0):
            self._say("現在是你自由出牌，不能過。")
            return
        self.selected = set()
        self._done()

    def hint(self) -> None:
        g = self.game
        if g is None or g.over or g.turn != 0:
            return
        if self.game_id == "bigtwo":
            stakes = self.rounds.advice() if self.match is not None else ""
            if stakes == "fold":
                self.prompt = "建議：收手。這手牌不容易贏，現在付比較少。"
                self.render()
                return
            cards = players.advice(g, self.level)
            if cards is None:
                self.prompt = "建議：過。"
                self.render()
                return
            self.selected = set(cards)
            self.prompt = "建議出選起來的牌，按「出牌」。" + ("勝算不錯，也可以先加碼。" if stakes == "raise" else "")
        elif self.game_id == "sevens":
            c, cover = g.suggest(0)
            self.hint_cards = {c}
            self.prompt = f"建議{'蓋' if cover else '出'} {c}。"
        else:
            c, t = g.suggest(0)
            self.hint_cards = {c} | ({t} if t else set())
            self.prompt = f"建議出 {c}" + (f"，撿 {t}。" if t else "（配不到，放到桌上）。")
        self.render()

    def _done(self) -> None:
        self.prompt = ""
        self._pace, self._skips = 1.0, 0
        self.coach.did()
        if self.game_id == "bigtwo":
            self.rounds.moved(0)
        self.render()
        self._schedule_ai()

    # ── 畫面 ──
    def fs(self, pt: float) -> int:
        pt *= 1.15                                # 牌桌留白多，文字放大一點比較好讀
        return max(6, round(pt * self.s / self.kd))

    def _card(self, x: float, y: float, c: Optional[Card], *, up: bool = True, raised: bool = False,
              glow: bool = False, small: float = 1.0, kind: str = "", obj=None, tag: str = "", angle: float = 0) -> None:
        cv = self.cv
        w, h = CW * small, CH * small
        if raised:
            y -= 26
        wpx, hpx = cardart.px(self, w), cardart.px(self, h)       # 高畫質牌面(Pillow);不行才用下面的 Tk 畫法
        face = c is not None and up
        img = cardart.poker(c.rank if c is not None and up else None, c.suit if c is not None and up else None,
                            wpx, hpx, up=face, glow=glow, angle=angle)
        if cardart.draw_centred(self, x + w / 2, y + h / 2, img):
            if tag:
                cv.itemconfigure(cv.find_all()[-1], tags=tag)
            if kind and face:
                self.hits.append((x, y, x + w, y + h, kind, obj))
            return
        if not up or c is None:
            cv.create_rectangle(x, y, x + w, y + h, fill="#3b5ba5", outline="#ffffff", width=2)
            cv.create_rectangle(x + 5, y + 5, x + w - 5, y + h - 5, fill="", outline="#8fb0ff")
            return
        cv.create_rectangle(x, y, x + w, y + h, fill="#fffdf8", outline="#f2c94c" if glow else "#555555",
                            width=4 if glow else 1)
        color = "#c62828" if c.red else "#1d1d1d"
        cv.create_text(x + 7 * small, y + 6 * small, text=c.rank_text, anchor="nw", fill=color,
                       font=(FONT, self.fs(12 * small), "bold"))
        cv.create_text(x + 7 * small, y + 24 * small, text="♣♦♥♠"[c.suit], anchor="nw", fill=color,
                       font=(FONT, self.fs(10 * small)))
        cv.create_text(x + w / 2, y + h * .62, text="♣♦♥♠"[c.suit], fill=color, font=(FONT, self.fs(24 * small)))
        if kind:
            self.hits.append((x, y, x + w, y + h, kind, obj))

    def _seat(self, p: int, count: int, extra: str = "") -> None:
        """名牌和蓋著的牌：對家排在上面一列，左右兩家的牌在名牌下面。"""
        g, friend = self.game, players.FRIENDS[p - 1]
        x, y = {1: (W - 30 - SEAT_W, 104), 2: (W / 2 - 172, 32), 3: (30, 104)}[p]
        score, note, ink = extra, f"剩 {count} 張", game_table.LOW if count <= 3 else ""
        if g.over and self.game_id != "bigtwo":
            note, ink = self._ended(p), ""
        if self.match is not None:
            score, (note, ink) = self.rounds.count(p), self.rounds.note(p, count)
        game_table.seat(self, x, y, SEAT_W, p, friend.name, note, score, turn=not g.over and g.turn == p, right=p == 1, note_ink=ink)
        if g.over and self.game_id == "bigtwo":                    # 打完了：剩下的牌翻開
            for k, c in enumerate(g.hands[p]):
                at = (W / 2 + 6 + k * 17, 24) if p == 2 else ({1: W - 30 - CW * .6, 3: 30}[p], 164 + k * 20)
                self._card(*at, c, small=.6)
            return
        if g.over and self.game_id == "sevens":                    # 蓋的牌翻開，看得出點數是哪裡來的
            step = min(20.0, 230 / max(1, len(g.covered[p])))
            for k, c in enumerate(sorted(g.covered[p])):
                at = (W / 2 + 6 + k * 17, 24) if p == 2 else ({1: W - 30 - CW * .6, 3: 30}[p], 164 + k * step)
                self._card(*at, c, small=.6)
            return
        self._backs(min(count, 13), *{1: (W - 58, 166, 90), 2: (W / 2 + 16, 56, 180), 3: (58, 166, 270)}[p])

    def _ended(self, p: int) -> str:
        """撿紅點、牌七打完了，名牌第二行寫的。"""
        n = len(self.game.covered[p] if self.game_id == "sevens" else self.game.captured[p])
        return f"撿了 {n} 張" if self.game_id == "pickred" else f"蓋 {n} 張" if n else "一張都沒蓋"

    def _backs(self, n: int, x: float, y: float, base: int) -> None:
        """蓋著的牌攤成扇形；(x, y) 是靠名牌那一端，`base` 是朝哪一邊。"""
        step = 15
        for i in range(n):
            q = i - (n - 1) / 2
            bow = abs(q) ** 1.6 * .5
            if base == 180:
                at = x + 26 + (n - 1 - i) * step, y + bow - 4, 180 - q * 1.6
            else:
                at = x + (bow if base == 270 else -bow), y + 22 + i * step, (270 if base == 270 else 90) + (-q if base == 270 else q) * 1.6
            self._card(at[0] - CW * BACK / 2, at[1] - CH * BACK / 2, None, up=False, small=BACK, angle=round(at[2] * 2) / 2,
                       glow=n == 1 and self.game_id == "bigtwo")                 # 只剩一張：那張亮著

    def render(self) -> None:
        cv, g = self.cv, self.game
        if g is None:
            return
        self.slide.stop()
        self.flight.begin(g)
        if self.game_id == "bigtwo":
            self.rounds.settle()
        cv.delete("all")
        self.hits = []
        self.hover.clear()
        self.coach.clear()
        cw, ch = cv.winfo_width(), cv.winfo_height()
        if cw < 2 or ch < 2:                                   # 還沒排過版才用預設；收著時也照視窗現在的大小
            cw, ch = int(W * self.kd), int(H * self.kd)
        self.s = min(cw / W, ch / H)                           # 先算好縮放,字級才跟得上
        self.ox, self.oy = (cw - W * self.s) / 2, (ch - H * self.s) / 2
        if not cardart.draw_felt(self, cw, ch, FELT[0]):         # 絨布牌桌(Pillow);不行就畫漸層
            steps = 12
            for k in range(steps):
                t = k / (steps - 1)
                a = [int(FELT[0][i:i + 2], 16) for i in (1, 3, 5)]
                b = [int(FELT[1][i:i + 2], 16) for i in (1, 3, 5)]
                col = "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b, strict=True))
                cv.create_rectangle(0, k * H / steps, W, (k + 1) * H / steps + 1, fill=col, outline="")
        if self.game_id == "pickred":
            def extra(p: int) -> str:
                return f"{g.score(p)} 分"
        elif self.game_id == "sevens":                         # 蓋的牌是暗的:只顯示張數,結束才算分
            def extra(p: int) -> str:
                return f"{g.score(p)} 點" if g.over else f"蓋 {len(g.covered[p])} 張" if g.covered[p] else ""
        else:
            def extra(p: int) -> str:
                return ""
        for p in (1, 2, 3):
            self._seat(p, len(g.hands[p]), extra(p))
        if not (self.match is not None and g.over):
            getattr(self, f"_center_{self.game_id}")()
        self._hand()
        self._teach()
        if self.game_id == "bigtwo":
            self.rounds.draw(W, H, FONT)
        elif self.nearly_done():
            game_table.button(self, W - 226, H - CH * HAND_SIZE["sevens"] - 86, 196, 40, "剩下的自動打完", self.finish_hand, tone=game_table.GOLD, on=True, size=11.5)
        cv.scale("all", 0, 0, self.s, self.s)
        cv.move("all", self.ox, self.oy)
        self._shown = g, g.turn
        self.flight.land()
        self.fx.redraw()                            # 勝負演出在最上層(實際像素)
        self.hover.again()
        self._after_turn()

    def _teach(self) -> None:
        """第一次玩：輪到你時，桌上的小紙條。"""
        g, coach = self.game, self.coach
        if not coach.on or g.over or g.turn != 0 or self._rush or self._must_pass() or self.selected and self.game_id == "pickred":
            return
        if self.game_id == "pickred":
            if len(g.table) <= 7:
                coach.draw("pair" if any(map(g.targets, g.hands[0])) else "none", W / 2, 362)
        elif self.game_id == "sevens":
            coach.draw("play" if g.options(0) else "cover", W / 2, 450)
        elif self.match is None or not self.match.can_fold(g, 0):                   # 有人加碼：說明列已經在問要不要收手
            raising = self.match is not None and self.match.number > 1 and self.match.can_raise(g, 0) and coach.wants("raise")
            coach.draw("raise" if raising else "first" if g.first else "free" if g.last is None else "beat", W / 2, 384)

    def _from(self) -> tuple[float, float]:
        """桌上新出現的牌是從哪裡來的：剛出牌的那一家。"""
        game, mover = self._shown
        return ((W / 2, H - 80), (W - 58, 260), (W / 2 + 110, 58), (58, 260))[mover if game is self.game else 0]

    def _table_card(self, x: float, y: float, c: Card, **how: Any) -> None:
        tag, small = f"table{c.rank}-{c.suit}", how.get("small", 1.0)
        self._card(x, y, c, tag=tag, **how)
        self.flight.put(c, tag, x + CW * small / 2, y + CH * small / 2, CW * small, CH * small, flies=True,
                        start=None if self.flight.dealt else self._from())

    def _hand(self) -> None:
        g = self.game
        hand = g.hands[0]
        n = len(hand)
        my_turn = g.turn == 0 and not g.over
        extra = (f"{g.score(0)} 分" if self.game_id == "pickred" else "" if self.game_id == "bigtwo" else f"{g.score(0)} 點" if g.over
                 else f"蓋 {len(g.covered[0])} 張" if g.covered[0] else "")
        size = HAND_SIZE[self.game_id]
        wide, tall = CW * size, CH * size
        top = H - tall - 34
        note, ink, score = self._ended(0) if g.over and self.game_id != "bigtwo" else f"剩 {n} 張", "", extra
        if self.match is not None:
            (note, ink), score = self.rounds.note(0, n), self.rounds.count(0)
        game_table.seat(self, 30, top - (52 if self.game_id == "sevens" else 74), SEAT_W, 0, "你", note, score, turn=my_turn, note_ink=ink)
        if not n:
            for k, c in enumerate(sorted(g.covered[0]) if self.game_id == "sevens" else ()):
                self._card(30 + k * 22, top + 22, c, small=.7)
            return
        gap = min(wide * .86, (W - 84 - wide) / max(1, n - 1))
        playable = set(g.options(0)) if self.game_id == "sevens" and my_turn else set()
        easy = {c for c in hand if g.targets(c)} if self.game_id == "pickred" and my_turn and self.coach.on else set()     # 第一次玩：撿得到的亮著
        bend = gap / math.radians(TILT)                          # 扇形的半徑
        for k, c in enumerate(hand):
            up, q = c in self.selected, k - (n - 1) / 2
            x = W / 2 + q * gap - wide / 2
            y = top + bend * (1 - math.cos(math.radians(q * TILT)))
            self.flight.put(c, f"hand{k}", x + wide / 2, y + tall / 2 - (26 if up else 0), wide, tall, wait=k * 28 if self.flight.dealt else 0,
                            start=(W / 2, H / 2 - 60) if self.flight.dealt else None)
            self._card(x, y, c, raised=up, glow=c in playable or c in self.hint_cards or c in easy,
                       small=size, kind="hand", obj=c, tag=f"hand{k}", angle=round(-q * TILT, 2))
            if my_turn and not up and (c in playable or not playable) and self.hits:
                self.hover.lift(self.hits[-1][:4], f"hand{k}")

    def _center_bigtwo(self) -> None:
        g = self.game
        cv = self.cv
        y = H / 2 - 118
        if g.last is None:
            game_table.slot(self, W / 2 - CW / 2, y, CW, CH, "自由\n出牌")
            return
        cards, who, kind = g.last
        x0 = W / 2 - (len(cards) * 46 + CW - 46) / 2
        for k, c in enumerate(cards):
            self._table_card(x0 + k * 46, y, c, angle=(1.5, -2, 2.5, -1, 1.5)[(k + c.rank) % 5])       # 隨手放下的，不會整整齊齊
        cv.create_text(W / 2, y + CH + 24, text=f"{SEAT_NAMES[who]}出：{bigtwo.KIND_NAME[kind[0]]}",
                       fill="#ffffff", font=(FONT, self.fs(12), "bold"))
        if g.passed:
            cv.create_text(W / 2, y + CH + 48, text="、".join(SEAT_NAMES[p] for p in sorted(g.passed)) + "　過",
                           fill="#cfe8d8", font=(FONT, self.fs(10)))

    def _center_sevens(self) -> None:
        g = self.game
        small, step, left = .66, 54, W / 2 - 348
        w, h = CW * small, CH * small
        for s in range(4):
            y = 171 + s * 69
            row = g.rows.get(s)
            game_table.lane(self, left - 6, y - 1, 12 * step + w + 12, h - 1)                     # 一種花色一條，從 A 排到 K
            for r in range(1, 14):
                x = left + (r - 1) * step
                if row is None or not row[0] <= r <= row[1]:
                    if r == 7 or row is not None and r in (row[0] - 1, row[1] + 1):          # 接下來可以放的位置
                        game_table.slot(self, x, y, w, h)
                        self.cv.create_text(x + w / 2, y + h / 2, text="♣♦♥♠"[s], fill="#9dbcae", font=(FONT, self.fs(14)))
                    continue
                self._table_card(x, y, Card(r, s), small=small)

    def _told(self) -> str:
        """撿紅點：剛才那一家出了什麼、翻到什麼，寫成一句。"""
        g = self.game
        who, flipped, rest = g.log[-1].partition("翻到")
        return f"{g.log[-2]}；翻到{rest}" if flipped and len(g.log) > 1 else g.log[-1]

    def _center_pickred(self) -> None:
        g = self.game
        cv = self.cv
        n = len(g.table)
        per_row, gap, small = (7, 82, 1.0) if n <= 14 else (9, 62, .76)
        top = 290 - ((n + per_row - 1) // per_row) * (CH * small + 8) / 2
        for k, c in enumerate(g.table):
            x = W / 2 - (min(n - k // per_row * per_row, per_row) * gap - gap + CW * small) / 2 + (k % per_row) * gap
            y = top + (k // per_row) * (CH * small + 8)
            glow = c in self.hint_cards or (self.selected and match_any(self.selected, c))
            self._table_card(x, y, c, glow=bool(glow), kind="table", obj=c, small=small)
            if self.selected and glow and self.hits:
                self.hover.lift(self.hits[-1][:4], f"table{c.rank}-{c.suit}")
        for k in range(min(3, len(g.stock))):
            self._card(W - 236 + k * 3, 22 - k * 2, None, up=False, small=.52)
        cv.create_text(W - 184, 50, text=f"牌堆 {len(g.stock)}", anchor="w", fill="#ffffff", font=(FONT, self.fs(11)))
        if g.log:
            cv.create_text(W / 2, H - CH * HAND_SIZE["pickred"] - 82, text=self._told(), fill="#ffe082", font=(FONT, self.fs(11)))


def level_box(foot: Any, records_path: str, game_id: str, changed: Callable[[str], None]) -> str:
    """按鈕列左邊的難度選單；回傳上次選的。"""
    from tkinter import ttk

    from .. import game_options
    names = players.levels(game_id)
    level = game_options.level(records_path, game_id, names)
    ttk.Label(foot, text="牌友", style=game_table.foot_style(foot, "TLabel")).pack(side="left", padx=(0, 6))
    box = ttk.Combobox(foot, values=list(names.values()), state="readonly", width=5, style=game_table.foot_style(foot, "TCombobox"))
    box.set(names[level])
    box.pack(side="left")

    def chosen(_event: Any) -> None:
        picked = list(names)[box.current()]
        box.selection_clear()
        game_options.set_level(records_path, game_id, picked)
        changed(picked)
    box.bind("<<ComboboxSelected>>", chosen)
    keep_buttons(foot)
    return level


def match_any(selected, c: Card) -> bool:
    return any(pickred.match(s, c) for s in selected)
