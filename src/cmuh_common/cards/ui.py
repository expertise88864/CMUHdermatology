# -*- coding: utf-8 -*-
"""撲克牌桌視窗(大老二、撿紅點、牌七 共用;使用者 2026-12-08)。

你坐下方,電腦坐右家、對家、左家(出牌順序:你 → 右家 → 對家 → 左家)。
畫面用 960×640 的基準座標畫,再依畫布實際大小等比例放大並置中;可以拉大視窗或全螢幕(F11)。Esc 馬上收起。
電腦每一步間隔約 0.7 秒,看得到牠們出了什麼。一局結束記進「我的戰績」(settings/game_records.json)。
"""
from __future__ import annotations

import logging
import random
from typing import Any, Callable, Optional

from .. import cardart, game_feats
from ..game_saves import Resumable
from ..game_window import keep_buttons, redraw_on_resize
from . import bigtwo, pickred, players, sevens
from .deck import Card

FONT = "Microsoft JhengHei UI"
W, H = 960, 640
CW, CH = 62, 88                      # 牌的大小(基準座標)
AI_DELAY_MS = 700
SEAT_NAMES = ("你", *(friend.name for friend in players.FRIENDS))
GAMES = {"bigtwo": (bigtwo, "大老二"), "pickred": (pickred, "撿紅點"), "sevens": (sevens, "牌七")}
FELT = ("#1f5f3f", "#2c7a52")


class CardTableWindow(Resumable):
    def __init__(self, root, *, game_id: str, records_path: str, rng: Optional[random.Random] = None) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.root = root
        self.game_id = game_id
        self.mod, self.title = GAMES[game_id]
        self.SAVE_TYPES = (Card, self.mod.Game)      # 三種遊戲的引擎都叫 Game，只能放自己的
        self.records_path = records_path
        self.rng = rng or random.Random()
        self.win = tk.Toplevel(root)
        self.win.title(self.title)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.minsize(1, 1)                   # 下面依螢幕縮放再設一次
        try:
            self.kd = max(1.0, float(self.win.tk.call("tk", "scaling")) / (96 / 72))
        except Exception:  # noqa: BLE001
            self.kd = 1.0
        self.s, self.ox, self.oy = self.kd, 0.0, 0.0
        # 按鈕列先排在最下面,畫布再填滿剩下的空間:視窗縮小時按鈕不會被擠掉(外審第 1 輪)。
        # 狀態文字自己一行、按鈕另一行(固定寬度):訊息再長也不會把「過」擠出視窗(外審第 2 輪)
        self.win.minsize(int(560 * self.kd), int(420 * self.kd))
        foot_box = ttk.Frame(self.win, padding=(8, 2))
        foot_box.pack(side="bottom", fill="x")
        self.msg = ttk.Label(foot_box, text="", foreground="#2c7c76", font=(FONT, 10, "bold"),
                             wraplength=int(520 * self.kd))     # 很長也只換行,不把視窗撐寬
        self.msg.pack(side="top", anchor="w")
        foot = ttk.Frame(foot_box)
        foot.pack(side="top", fill="x", pady=(2, 2))
        self.foot = foot
        self.cv = tk.Canvas(self.win, width=int(W * self.kd), height=int(H * self.kd), highlightthickness=0,
                            bd=0, bg=FELT[0])
        self.cv.pack(fill="both", expand=True)
        redraw_on_resize(self.cv, self.render)
        self.cv.bind("<Button-1>", self._click)
        for text, cmd in (("收起 Esc", self.hide), ("全螢幕", self.toggle_fullscreen), ("規則", self.show_rules), ("新局", self.new_game),
                          ("提示", self.hint)) + ((("過", self.pass_turn), ("出牌", self.play_selected))
                                                if game_id == "bigtwo" else ()):
            ttk.Button(foot, text=text, command=cmd, width=max(7, len(text))).pack(side="right", padx=(0, 4))
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.win.bind("<F11>", lambda _e: self.toggle_fullscreen())
        self.win.bind("<Escape>", lambda _e: self.hide())        # 有人靠近時馬上收起來；離開全螢幕按 F11
        self.win.bind("<Return>", lambda _e: self.play_selected())
        self.level = level_box(self.foot, records_path, game_id, self._set_level)
        self._after = None
        self.game: Any = None                 # bigtwo.Game / pickred.Game / sevens.Game
        self.selected: set = set()
        self.hits: list = []                  # (x1, y1, x2, y2, 種類, 物件) 基準座標
        self.recorded = False
        self.hint_cards: set = set()
        self.prompt = ""                      # 這一步專用的提示(選桌牌、建議);換手或出牌後清掉
        from ..game_fx import ResultFx        # 一局結束的勝負演出(使用者 2026-12-09)
        self.fx = ResultFx(self.win, self.cv, on_again=self.new_game)
        self.new_game()

    def _set_level(self, level: str) -> None:
        self.level = level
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

    def resumed(self) -> None:
        self.selected, self.hint_cards, self.prompt, self.recorded = set(), set(), "", False
        self.render()
        self._schedule_ai()

    def progress_note(self) -> str:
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
        messagebox.showinfo(f"{self.title}規則", f"{self.mod.RULES}\n\n{players.about(self.game_id)}", parent=self.win)

    def _cancel(self) -> None:
        if self._after is not None:
            try:
                self.win.after_cancel(self._after)
            except Exception:  # noqa: BLE001
                pass
            self._after = None

    # ── 對局 ──
    def new_game(self) -> None:
        self._cancel()
        self.fx.dismiss()
        self.game = self.mod.Game(rng=random.Random(self.rng.randrange(1 << 30)))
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
            return
        self._cancel()
        self._after = self.win.after(AI_DELAY_MS, self._ai_step)

    def _ai_step(self) -> None:
        self._after = None
        g = self.game
        if g is None or g.over or g.turn == 0:
            return
        try:
            players.move(g, g.turn, self.level, self.rng)
        except Exception:  # noqa: BLE001
            logging.warning("[%s] 電腦出牌失敗", self.title, exc_info=True)
            return
        self.render()
        self._schedule_ai()

    def _after_turn(self) -> None:
        """輪到你或結束時:更新提示文字、結束就記戰績。"""
        g = self.game
        if g is None:
            return
        if g.over:
            result = self.result()
            text = {"win": "你贏了！", "loss": "這局輸了，再來一局？", "draw": "平手！"}[result]
            if self.game_id != "bigtwo":
                text += "　" + "　".join(f"{SEAT_NAMES[p]} {g.score(p)} 分" for p in range(4))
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
                titles = {"bigtwo": {"win": "出完了！"}, "pickred": {"win": "紅點全收！"}, "sevens": {"win": "牌七稱王！"}}
                detail = "　".join(f"{SEAT_NAMES[p]} {g.score(p)} 分" for p in range(4)) if self.game_id != "bigtwo"                     else ("" if result == "win" else f"{SEAT_NAMES[g.winner]}先出完了")
                self.fx.show(result, title=titles[self.game_id].get(result, ""), detail=detail,
                             badges=([f"連勝 ×{streak}"] if result == "win" and streak >= 2 else []) + feats)
            return
        if g.turn != 0:                                         # 電腦的回合:不要叫你出牌(外審第 1 輪)
            self.prompt = ""
            self._say(f"{SEAT_NAMES[g.turn]}出牌中…")
            return
        if self.prompt:                                         # 選桌牌、提示:重畫後保留
            self._say(self.prompt)
            return
        if self.game_id == "bigtwo":
            if g.first:
                self._say("你有梅花 3，第一手要包含它。點牌選取，按「出牌」（或 Enter）。")
            elif g.last is None:
                self._say("輪到你自由出牌。")
            else:
                self._say(f"輪到你：要壓過 {bigtwo.KIND_NAME[g.last[2][0]]}，或按「過」。")
        elif self.game_id == "sevens":
            self._say("輪到你：點一張發亮的牌出牌。" if g.options(0) else "沒有牌能出：點一張要蓋起來的牌。")
        else:
            self._say("輪到你：點一張手牌（能配對就撿走，配不到就放到桌上）。")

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
                self.click_item(kind, obj)
                return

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

    def play_selected(self) -> None:
        g = self.game
        if self.game_id != "bigtwo" or g is None or g.over or g.turn != 0:
            return
        if not g.play(0, sorted(self.selected, key=bigtwo.value)):
            self._say("這樣出不行：要是合法牌型，而且要壓過上一手（第一手要有梅花 3）。")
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
            cards = g.suggest(0)
            if cards is None:
                self.prompt = "建議：過。"
                self.render()
                return
            self.selected = set(cards)
            self.prompt = "建議出選起來的牌，按「出牌」。"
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
        self.render()
        self._schedule_ai()

    # ── 畫面 ──
    def _fs(self, pt: float) -> int:
        pt *= 1.15                                # 牌桌留白多，文字放大一點比較好讀
        return max(6, round(pt * self.s / self.kd))

    def _card(self, x: float, y: float, c: Optional[Card], *, up: bool = True, raised: bool = False,
              glow: bool = False, small: float = 1.0, kind: str = "", obj=None) -> None:
        cv = self.cv
        w, h = CW * small, CH * small
        if raised:
            y -= 18
        wpx, hpx = cardart.px(self, w), cardart.px(self, h)       # 高畫質牌面(Pillow);不行才用下面的 Tk 畫法
        face = c is not None and up
        img = cardart.poker(c.rank if c is not None and up else None, c.suit if c is not None and up else None,
                            wpx, hpx, up=face, glow=glow)
        if cardart.draw_image(self, x, y, img, wpx):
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
                       font=(FONT, self._fs(12 * small), "bold"))
        cv.create_text(x + 7 * small, y + 24 * small, text="♣♦♥♠"[c.suit], anchor="nw", fill=color,
                       font=(FONT, self._fs(10 * small)))
        cv.create_text(x + w / 2, y + h * .62, text="♣♦♥♠"[c.suit], fill=color, font=(FONT, self._fs(24 * small)))
        if kind:
            self.hits.append((x, y, x + w, y + h, kind, obj))

    def _seat(self, p: int, count: int, extra: str = "") -> None:
        cv = self.cv
        pos = {1: (W - 120, H / 2 - 60, "v"), 2: (W / 2 - 120, 18, "h"), 3: (40, H / 2 - 60, "v")}[p]
        x, y, d = pos
        g = self.game
        turn = g is not None and not g.over and g.turn == p
        for k in range(min(count, 13)):
            if d == "h":
                self._card(x + k * 14, y, None, up=False, small=.6)
            else:
                self._card(x, y + k * 8, None, up=False, small=.6)
        label = f"{SEAT_NAMES[p]}　{count} 張{extra}" + ("　◀ 出牌中" if turn else "")
        if d == "h":
            lx, ly, anchor = x + 120, y + 64, "center"
        elif p == 3:                                           # 左家:字往右排,不會超出左邊
            lx, ly, anchor = x - 20, y + 176, "w"
        else:                                                  # 右家:字往左排
            lx, ly, anchor = x + CW * .6 + 20, y + 176, "e"
        cv.create_text(lx, ly, text=label, anchor=anchor, fill="#ffe082" if turn else "#ffffff",
                       font=(FONT, self._fs(12), "bold"))
        cv.create_text(lx, ly + 20, text=players.FRIENDS[p - 1].note, anchor=anchor, fill="#cfe8d8", font=(FONT, self._fs(10)))

    def render(self) -> None:
        cv, g = self.cv, self.game
        if g is None:
            return
        cv.delete("all")
        self.hits = []
        cw, ch = cv.winfo_width(), cv.winfo_height()
        if not cv.winfo_ismapped() or cw < 2 or ch < 2:        # 還沒顯示出來:用預設大小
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
                return f"　{g.score(p)} 分"
        elif self.game_id == "sevens":                         # 蓋的牌是暗的:只顯示張數,結束才算分
            def extra(p: int) -> str:
                return f"　蓋 {len(g.covered[p])} 張"
        else:
            def extra(p: int) -> str:
                return ""
        for p in (1, 2, 3):
            self._seat(p, len(g.hands[p]), extra(p))
        getattr(self, f"_center_{self.game_id}")()
        self._hand()
        cv.scale("all", 0, 0, self.s, self.s)
        cv.move("all", self.ox, self.oy)
        self.fx.redraw()                            # 勝負演出在最上層(實際像素)
        self._after_turn()

    def _hand(self) -> None:
        g = self.game
        hand = g.hands[0]
        n = len(hand)
        if not n:
            return
        gap = min(CW + 6, (W - 160) / max(1, n))
        x0 = W / 2 - (gap * (n - 1) + CW) / 2
        playable = set(g.options(0)) if self.game_id == "sevens" and g.turn == 0 and not g.over else set()
        for k, c in enumerate(hand):
            glow = c in playable or c in self.hint_cards
            self._card(x0 + k * gap, H - CH - 28, c, raised=c in self.selected, glow=glow, kind="hand", obj=c)
        mine = ""
        if self.game_id == "pickred":
            mine = f"　{g.score(0)} 分"
        elif self.game_id == "sevens":
            mine = f"　蓋 {len(g.covered[0])} 張"
        self.cv.create_text(W / 2, H - 12, text=f"你　{n} 張{mine}",
                            fill="#ffe082" if g.turn == 0 and not g.over else "#ffffff",
                            font=(FONT, self._fs(11), "bold"))

    def _center_bigtwo(self) -> None:
        g = self.game
        cv = self.cv
        if g.last is None:
            cv.create_text(W / 2, H / 2 - 30, text="（自由出牌）", fill="#cfe8d8", font=(FONT, self._fs(12)))
            return
        cards, who, kind = g.last
        x0 = W / 2 - (len(cards) * 40 + CW - 40) / 2
        for k, c in enumerate(cards):
            self._card(x0 + k * 40, H / 2 - 90, c)
        cv.create_text(W / 2, H / 2 + 14, text=f"{SEAT_NAMES[who]}出：{bigtwo.KIND_NAME[kind[0]]}",
                       fill="#ffffff", font=(FONT, self._fs(12), "bold"))
        if g.passed:
            cv.create_text(W / 2, H / 2 + 38, text="pass：" + "、".join(SEAT_NAMES[p] for p in sorted(g.passed)),
                           fill="#cfe8d8", font=(FONT, self._fs(10)))

    def _center_sevens(self) -> None:
        g = self.game
        for s in range(4):
            y = 130 + s * 62
            self.cv.create_text(W / 2 - 330, y + 26, text="♣♦♥♠"[s], fill="#ffffff", font=(FONT, self._fs(18)))
            row = g.rows.get(s)
            if row is None:
                continue
            for r in range(row[0], row[1] + 1):
                self._card(W / 2 - 300 + (r - 1) * 46, y, Card(r, s), small=.62)

    def _center_pickred(self) -> None:
        g = self.game
        cv = self.cv
        n = len(g.table)
        per_row = 8
        for k, c in enumerate(g.table):
            x = W / 2 - (min(n, per_row) * 70) / 2 + (k % per_row) * 70
            y = H / 2 - 120 + (k // per_row) * 96
            glow = c in self.hint_cards or (self.selected and match_any(self.selected, c))
            self._card(x, y, c, glow=bool(glow), kind="table", obj=c)
        cv.create_text(W / 2 + 330, H / 2 - 150, text=f"牌堆 {len(g.stock)}", fill="#ffffff",
                       font=(FONT, self._fs(11)))
        if g.log:
            cv.create_text(W / 2, H / 2 + 110, text=g.log[-1], fill="#ffe082", font=(FONT, self._fs(11)))


def level_box(foot: Any, records_path: str, game_id: str, changed: Callable[[str], None]) -> str:
    """按鈕列左邊的難度選單；回傳上次選的。"""
    from tkinter import ttk

    from .. import game_options
    names = players.levels(game_id)
    level = game_options.level(records_path, game_id, names)
    ttk.Label(foot, text="牌友").pack(side="left", padx=(0, 6))
    box = ttk.Combobox(foot, values=list(names.values()), state="readonly", width=5)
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
