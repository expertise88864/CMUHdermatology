# -*- coding: utf-8 -*-
"""跳棋視窗(使用者 2026-12-10:要精緻、細緻度高,勝負要有動態畫面)。

點自己的彈珠,能到的洞會出現半透明的彈珠(連跳也算),再點要去的洞。彈珠會照路線一跳一跳地過去。
對手是電腦:一位(坐對面)或兩位(三人同桌);「困難」會想三步,在背景執行緒想。
有人到家時,終點三角區的彈珠依序彈起發光,然後播共用的勝負演出(game_fx),記進「我的戰績」。
"""
from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import Optional

from .. import cardart, game_art, game_feats, game_options, game_records, game_table
from ..game_review import Review
from ..game_window import FONT, ScaledGameWindow
from . import checkers as ck
from . import checkers_art as art

GAP = 35.5                                   # 洞距(基準座標)
CX, CY = 318, 322                            # 棋盤中心
MARBLE = .8                                  # 彈珠直徑 / 洞距
PX = 632                                     # 右邊面板
FRAME_MS = 16
STEP_MS, JUMP_MS = 150, 230                  # 走一格 / 跳一下的時間
AI_DELAY_MS = 380
WAVE_MS = 1500                               # 到家的慶祝


def _ease(t: float) -> float:
    return t * t * (3 - 2 * t)


class CheckersWindow(ScaledGameWindow):
    BG = "#3b2414"
    FELT = "wood"
    SAVE_FIELDS = ("game", "level", "n_players", "hinted")
    SAVE_TYPES = (ck.Game, ck.Player)
    FX_TITLES = {"win": "全員到家！", "loss": "被搶先了", "draw": "和局"}
    SEAT_NAMES = ("你", "老穩", "阿急")
    SEAT_FACES = (0, 2, 1)                       # 跟牌桌上是同一位

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="跳棋", game_id="checkers", records_path=records_path)
        self.rng = rng or random.Random()
        self.button("規則", lambda: self.show_text("跳棋規則", ck.RULES))
        self.button("提示", self.hint)
        self.button("悔棋", self.undo)
        self.button("新局", self.new_game)
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.win.bind("<Control-z>", lambda _e: self.undo())
        self.level, self.n_players = game_options.level(records_path, "checkers", ck.LEVELS, "normal" if game_records.played(records_path, "checkers") else "easy"), 2
        self.each = ck.FULL
        self.anim: Optional[dict] = None
        self.wave: Optional[dict] = None
        self._anim_after = None
        self._thought: Optional[Review] = None       # 正在背景想的那一步
        self.new_game()

    # ── 局 ──
    def new_game(self) -> None:
        self.set_aside()
        self.cancel()
        self._stop_thinking()
        self._stop_anim()
        self.game = ck.Game(self.n_players, self.level, random.Random(self.rng.randrange(1 << 30)), self.each)
        self.sel: Optional[int] = None
        self.hint_mv: Optional[tuple] = None
        self.hinted = False
        self.recorded = False
        self._waved = False
        self._streak = 0
        self.render()
        self._next()

    def set_option(self, level: Optional[str] = None, players: Optional[int] = None, each: int = 0) -> None:
        self.set_aside()
        if level:
            self.level = level
            game_options.set_level(self.records_path, "checkers", level)
        if players:
            self.n_players = players
        self.each = each or self.each
        self.new_game()

    def stop_turn(self) -> None:
        super().stop_turn()
        self._stop_thinking()
        self._stop_anim()

    def resumed(self) -> None:
        self.sel, self.hint_mv, self.recorded, self._waved, self._streak = None, None, False, False, 0
        self.each = self.game.each
        self.render()
        self._next()

    def started(self) -> bool:
        return bool(self.game.history)

    def progress_note(self) -> str:
        return f"你到家 {self.game.arrived(0)}/{self.game.each} 顆"

    def close(self) -> None:
        self._stop_anim()
        super().close()

    @property
    def busy(self) -> bool:
        return self.anim is not None or self.wave is not None

    def _think(self, level: str, done: Callable[[Optional[tuple]], None]) -> None:
        """這一步走哪裡。「困難」在背景想，想好了才呼叫 `done`；中途悔棋、換局就作廢。"""
        g = self.game
        if level != "hard":
            done(g.suggest(level))
            return
        snap = ck.Game(len(g.players), level, random.Random(self.rng.randrange(1 << 30)), g.each)
        snap.board, snap.turn, snap.history = list(g.board), g.turn, list(g.history)
        self._thought = Review(self.win, snap.suggest)

        def ready(mv: Optional[tuple]) -> None:
            self._thought = None
            done(mv)
        self._thought.when_ready(ready)

    def _stop_thinking(self) -> None:
        if self._thought is not None:
            self._thought.cancel()
            self._thought = None

    def _next(self) -> None:
        g = self.game
        if g.over:
            if g.winner is not None and self.wave is None and not self._waved:
                self._waved = True
                self._start_wave(g.winner)
                return
            self._finish()
            return
        if g.turn == 0:
            self.say(self._your_turn())
            return
        self.say(f"{self.SEAT_NAMES[g.turn]}（{ck.NAMES[g.players[g.turn].color]}）思考中…")
        self.later(AI_DELAY_MS, self._ai_move)

    def worth_keeping(self) -> bool:
        return any(h[0] == 0 for h in self.game.history)

    def _your_turn(self) -> str:
        if self.worth_keeping():
            return f"輪到你：點一顆紅色彈珠，再點要去的洞。還差 {self.game.each - self.game.arrived(0)} 顆到家。"
        if self._aside:
            return "開了新的一局。按「悔棋」可以回到剛才那一局。"
        return "把紅色彈珠全部送到對面的角，先到齊的贏。點一顆，再點要去的洞。"

    def _ai_move(self) -> None:
        g = self.game
        if g.over or g.turn == 0 or self.busy or self._thought is not None:
            return

        def moved(mv: Optional[tuple]) -> None:
            if mv is None:                        # 理論上不會發生:沒有路可走就換下一位
                g.turn = (g.turn + 1) % len(g.players)
                self._next()
                return
            self._move(*mv)
        self._think(g.level, moved)

    def _move(self, frm: int, to: int) -> None:
        g = self.game
        seat = g.turn
        path = g.play(frm, to)
        if path is None:
            return
        self._stop_thinking()                     # 提示還在想就自己走了:不用再說
        if seat == 0:
            self._aside = None
        self.sel, self.hint_mv = None, None
        if g.over:                                # 勝負在這一步就定了:先記戰績(動畫中換局或關視窗也不會漏記,外審第 1 輪)
            self._persist(self._result())
        self._animate(seat, path)

    def _result(self) -> str:
        g = self.game
        return "draw" if g.drawn else ("win" if g.winner == 0 else "loss")

    def _persist(self, res: str) -> None:
        """記戰績一次(不播演出);用了提示的局不記。"""
        if self.recorded or self.hinted:
            return
        self.recorded = True
        self._streak = 0
        self._feats = game_feats.settle(self, res)
        try:
            if game_records.record(self.records_path, self.game_id, res):
                self._streak = game_records.streak(self.records_path, self.game_id)
                who = self.game.winner                   # 你贏了每一位；輸給誰就只算那一位贏你
                game_records.meet(self.records_path, {self.SEAT_NAMES[p.seat]: (int(who == 0), int(who == p.seat)) for p in self.game.players[1:]
                                                      if who in (0, p.seat)}, self.game_id)
        except Exception:  # noqa: BLE001
            import logging
            logging.warning("[跳棋] 記戰績失敗", exc_info=True)

    def _finish(self) -> None:
        g = self.game
        res = self._result()
        n = sum(1 for h in g.history if h[0] == 0)
        text = {"win": f"你贏了！{n} 步全員到家。",
                "loss": f"{self.SEAT_NAMES[g.winner or 0]}先到家了，你到了 {g.arrived(0)} 顆。",
                "draw": "每人走滿 150 步，和局。"}[res]
        if self.hinted:
            self.say(text + "（用了提示，不列入戰績）（F2 新局）")
            self.end_fx(res, badges=["提示局・不列入戰績"])
        else:
            self.say(text + "（F2 新局）")
            self._persist(res)                    # 平常在落子時就記了;這裡只是保險
            self.end_fx(res, streak=getattr(self, "_streak", 0), badges=getattr(self, "_feats", []))

    # ── 玩家操作 ──
    def click_hole(self, i: int) -> None:
        g = self.game
        if g.over or self.busy or g.turn != 0:
            return
        if self.sel is not None and i in ck.moves_from(g.board, self.sel):
            self._move(self.sel, i)
            return
        if self.sel is not None and g.board[i] != 0:      # 到不了：說為什麼，選著的不放掉
            self.say("那個洞有彈珠了。" if g.board[i] > 0 else "那裡到不了。走到旁邊的空洞，或跳過緊鄰的一顆，落在正後面。")
            return
        self.sel = i if g.board[i] == 0 and i != self.sel else None
        self.render()
        self.say("這一顆被擋住了，換一顆。" if self.sel is not None and not ck.moves_from(g.board, i) else
                 "紅色的才是你的彈珠。" if g.board[i] > 0 else self._your_turn())

    def undo(self) -> None:
        g = self.game
        if self.busy or self.recorded:
            return
        if not self.worth_keeping():                     # 這一局還沒動：回到開新局之前那一局
            self.bring_back()
            return
        self.cancel()
        self._stop_thinking()
        self.fx.dismiss()
        while g.history:                          # 退回到你上一步之前
            seat = g.history[-1][0]
            g.undo()
            if seat == 0:
                break
        self.sel = self.hint_mv = None
        self._waved = False
        self.render()
        self._next()

    def hint(self) -> None:
        g = self.game
        if g.over or self.busy or g.turn != 0 or self._thought is not None:
            return
        self.hinted = True

        def told(mv: Optional[tuple]) -> None:
            self.hint_mv = mv
            self.sel = mv[0] if mv else None
            self.render()
            self.say("建議走金色那一步（這局不列入戰績）。")
        self._think("normal" if g.level == "easy" else g.level, told)      # 不比對手弱

    # ── 動畫 ──
    def _after_frame(self, fn) -> None:
        self._anim_after = self.win.after(FRAME_MS, fn)

    def _stop_anim(self) -> None:
        if self._anim_after is not None:
            try:
                self.win.after_cancel(self._anim_after)
            except Exception:  # noqa: BLE001
                pass
            self._anim_after = None
        self.anim = self.wave = None

    def _animate(self, seat: int, path: list) -> None:
        segs = []
        for a, b in zip(path, path[1:], strict=False):
            jump = b not in ck.NEIGHBORS[a]
            segs.append((a, b, JUMP_MS if jump else STEP_MS, jump))
        self.anim = {"seat": seat, "to": path[-1], "segs": segs, "k": 0, "t0": None, "path": path}
        self.render()
        self._tick()

    def _tick(self) -> None:
        self._anim_after = None
        a = self.anim
        if a is None:
            return
        import time
        now = time.monotonic() * 1000
        if a["t0"] is None:
            a["t0"] = now
        a_, b_, dur, jump = a["segs"][a["k"]]
        t = min(1.0, (now - a["t0"]) / dur)
        self._place_mover(a_, b_, _ease(t), jump)
        if t >= 1.0:
            a["k"] += 1
            a["t0"] = now
            if a["k"] >= len(a["segs"]):
                self.anim = None
                self.render()
                self._next()
                return
        self._after_frame(self._tick)

    def finish_animations(self) -> None:
        """測試用:把動畫、慶祝和電腦的回合一次跑完。"""
        for _ in range(2000):
            if self.anim is not None:
                self.anim["k"] = len(self.anim["segs"]) - 1
                self.anim["t0"] = -1e12
                self._tick()
            elif self.wave is not None:
                self.wave["t0"] = -1e12
                self._wave_tick()
            elif self._after is not None and not self.game.over and self.game.turn != 0:
                self.cancel()
                self._ai_move()
            else:
                return

    def _base_xy(self, i: int) -> tuple:
        x, y = art.cell_xy(i, GAP)
        return CX + x, CY + y

    def _place_mover(self, a: int, b: int, t: float, jump: bool) -> None:
        """移動中的彈珠(畫在實際像素上,不用整個重畫)。跳躍時往上拋,影子留在地上變小。"""
        (x1, y1), (x2, y2) = self._base_xy(a), self._base_xy(b)
        x, y = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        lift = math.sin(math.pi * t) * GAP * (.62 if jump else .12)
        s, ox, oy = self.s, self.ox, self.oy
        items = self.cv.find_withtag("mover")
        shadow = self.cv.find_withtag("mover_shadow")
        r = GAP * MARBLE / 2 * (1 - .35 * lift / GAP)
        if shadow:
            self.cv.coords(shadow[0], ox + (x - r) * s, oy + (y + r * .35) * s, ox + (x + r) * s, oy + (y + r * .95) * s)
        if items:
            kind = self.cv.type(items[0])
            if kind == "image":
                self.cv.coords(items[0], ox + x * s, oy + (y - lift) * s)
            else:
                rr = GAP * MARBLE / 2
                self.cv.coords(items[0], ox + (x - rr) * s, oy + (y - lift - rr) * s, ox + (x + rr) * s,
                               oy + (y - lift + rr) * s)

    def _start_wave(self, seat: int) -> None:
        p = self.game.players[seat]
        order = sorted((i for i in p.target if self.game.board[i] == seat), key=lambda i: -p.progress(i))
        self.wave = {"seat": seat, "order": order, "t0": None}
        winner = "你" if seat == 0 else self.SEAT_NAMES[seat]
        self.say(f"{winner}的彈珠全部到家了！")
        self.render()
        self._wave_tick()

    def _wave_tick(self) -> None:
        self._anim_after = None
        w = self.wave
        if w is None:
            return
        import time
        now = time.monotonic() * 1000
        if w["t0"] is None:
            w["t0"] = now
        el = now - w["t0"]
        if el >= WAVE_MS:
            self.wave = None
            self.render()
            self._finish()
            return
        lifted = w.setdefault("lift", {})
        for k, i in enumerate(w["order"]):
            t = (el - k * 70) / 420.0
            hop = math.sin(math.pi * t) * GAP * .45 if 0 <= t <= 1 else 0.0
            prev = lifted.get(i, 0.0)
            if hop != prev:                           # 整組(圖片或 Tk 退回畫法的兩個圓)一起往上移
                self.cv.move(f"wave{i}", 0, -(hop - prev) * self.s)
                lifted[i] = hop
        self._after_frame(self._wave_tick)

    # ── 畫面 ──
    def render_scene(self) -> None:
        cv, g = self.cv, self.game
        bw, bh = art.board_size(GAP)
        seats = tuple((p.home, p.color) for p in g.players)
        hifi = self._draw_board(CX - bw / 2, CY - bh / 2, seats)
        if not hifi:
            self._tk_board()
        moving = self.anim["to"] if self.anim else None
        waving = set(self.wave["order"]) if self.wave else set()
        if self.wave:
            self.wave["lift"] = {}                       # 重畫後都在原位
        targets = ck.moves_from(g.board, self.sel) if (self.sel is not None and not self.busy) else {}
        last = g.history[-1] if g.history and not self.anim else None
        if last:                                   # 上一步的路線(淡淡的虛線)
            pts = [c for i in last[3] for c in self._base_xy(i)]
            if len(pts) >= 4:
                cv.create_line(*pts, fill=art.SEAT_TINT[g.players[last[0]].color], width=3, dash=(6, 5),
                               capstyle="round")
        d = cardart.px(self, GAP * MARBLE)
        r = GAP * MARBLE / 2
        for i, v in enumerate(g.board):
            x, y = self._base_xy(i)
            if v >= 0 and i != moving:
                mode = "glow" if (i == self.sel or i in waving) else "plain"
                img = art.marble(g.players[v].color, d, mode) if hifi else None
                if img is not None:
                    photo = cardart._photos(self).get(img)
                    if photo is not None:
                        cv.create_image(x, y, image=photo, tags=(f"wave{i}",) if i in waving else ())
                    else:
                        self._tk_marble(x, y, r, g.players[v].color, i == self.sel, f"wave{i}" if i in waving else "")
                else:
                    self._tk_marble(x, y, r, g.players[v].color, i == self.sel, f"wave{i}" if i in waving else "")
            elif i in targets:
                img = art.marble("gold" if self.hint_mv and i == self.hint_mv[1] else "ruby", d, "ghost") if hifi else None
                photo = cardart._photos(self).get(img) if img is not None else None
                if photo is not None:
                    cv.create_image(x, y, image=photo)
                else:
                    cv.create_oval(x - r * .5, y - r * .5, x + r * .5, y + r * .5, fill="#ffcdd2", outline="#c62828")
                cv.create_oval(x - r - 2, y - r - 2, x + r + 2, y + r + 2, outline="#ffe082", width=2)   # 可以走的洞:金邊
            if self.hint_mv and i == self.hint_mv[0] and not self.busy:
                cv.create_oval(x - r - 5, y - r - 5, x + r + 5, y + r + 5, outline="#ffd54f", width=3)
            self.hit(x - GAP / 2, y - GAP / 2, x + GAP / 2, y + GAP / 2, lambda i=i: self.click_hole(i))
        if self.anim:
            self._draw_mover(d, r, hifi)
        self._panel()

    def _draw_board(self, x: float, y: float, seats: tuple) -> bool:
        key = (round(GAP * self.s, 2), seats)
        cur = getattr(self, "_ck_board", None)
        if cur is None or cur[0] != key:
            self._ck_board = None
            img = art.board(GAP * self.s, seats)
            if img is None:
                return False
            try:
                from PIL import ImageTk
                photo = ImageTk.PhotoImage(img, master=self.cv)
            except Exception:  # noqa: BLE001
                return False
            self._ck_board = cur = (key, photo)
        self.cv.create_image(x, y, image=cur[1], anchor="nw")
        return True

    def _draw_mover(self, d: int, r: float, hifi: bool) -> None:
        a = self.anim
        if a is None:
            return
        color = self.game.players[a["seat"]].color
        x, y = self._base_xy(a["segs"][a["k"]][0] if a["k"] < len(a["segs"]) else a["to"])
        self.cv.create_oval(x - r, y + r * .35, x + r, y + r * .95, fill="#1a0e06", outline="", stipple="gray50",
                            tags=("mover_shadow",))
        img = art.marble(color, d, "glow") if hifi else None
        photo = cardart._photos(self).get(img) if img is not None else None
        if photo is not None:
            self.cv.create_image(x, y, image=photo, tags=("mover",))
        else:
            self.cv.create_oval(x - r, y - r, x + r, y + r, fill=art.PALETTE[color][1], outline="#000", tags=("mover",))

    def _tk_marble(self, x: float, y: float, r: float, color: str, sel: bool, tag: str = "") -> None:
        light, main, dark, _b = art.PALETTE[color]
        tags = (tag,) if tag else ()
        self.cv.create_oval(x - r, y - r, x + r, y + r, fill=main, outline="#ffd54f" if sel else dark, width=3 if sel else 1,
                            tags=tags)
        self.cv.create_oval(x - r * .55, y - r * .6, x - r * .1, y - r * .2, fill=light, outline="", tags=tags)

    def _tk_board(self) -> None:
        cv = self.cv
        for tri in art._star(GAP, 1.3):
            cv.create_polygon(*[c for x, y in tri for c in (CX + x, CY + y)], fill="#a8723f", outline="#5b3417", width=3)
        for i in range(len(ck.CELLS)):
            x, y = self._base_xy(i)
            cv.create_oval(x - 9, y - 9, x + 9, y + 9, fill="#3d2412", outline="#e9c690")

    def _panel(self) -> None:
        cv, g = self.cv, self.game
        x0, x1 = PX, 944
        game_art.draw_panel(self, x0, 16, x1 - x0, 604)
        game_table.heading(self, x0 + 18, 40, "對手")
        for k, (n, name) in enumerate(((2, "一位"), (3, "兩位"))):
            game_table.button(self, x0 + 18 + k * 142, 56, 134, 34, name, lambda n=n: self.set_option(players=n), on=n == self.n_players)
        game_table.heading(self, x0 + 18, 112, "彈珠")
        for k, (n, name) in enumerate(((ck.FULL, "10 顆"), (ck.SHORT, "6 顆，短局"))):
            game_table.button(self, x0 + 18 + k * 142, 128, 134, 34, name, lambda n=n: self.set_option(each=n), on=n == self.each)
        game_table.heading(self, x0 + 18, 184, "難度")
        for k, (lv, name) in enumerate(ck.LEVELS.items()):
            game_table.button(self, x0 + 18 + k * 95, 200, 86, 34, name, lambda lv=lv: self.set_option(level=lv), on=lv == self.level)
        game_table.heading(self, x0 + 18, 256, "到家進度")
        d = cardart.px(self, 22)
        for k, p in enumerate(g.players):
            y = 300 + k * 72
            turn = not g.over and g.turn == k
            if turn:
                game_art.draw_panel(self, x0 + 10, y - 32, x1 - x0 - 20, 70, "#fffaf0", "#fbeccb", "#d4a14a")
            game_table.portrait(self, x0 + 18, y - 24, self.SEAT_FACES[k], 48)
            img = art.marble(p.color, d, "plain")                # 臉的右下角是牠的彈珠
            photo = cardart._photos(self).get(img) if img is not None else None
            if photo is not None:
                cv.create_image(x0 + 60, y + 17, image=photo)
            else:
                cv.create_oval(x0 + 50, y + 7, x0 + 70, y + 27, fill=art.PALETTE[p.color][1], outline="")
            cv.create_text(x0 + 82, y - 10, text=self.SEAT_NAMES[k], anchor="w", fill="#3e2723", font=(FONT, self.fs(11.5), "bold"))
            n = g.arrived(k)
            cv.create_text(x1 - 22, y - 8, text=f"{n}/{g.each}", anchor="e", fill="#5d4037", font=(FONT, self.fs(10)))
            bx1, bx2 = x0 + 82, x1 - 22
            cv.create_rectangle(bx1, y + 10, bx2, y + 22, fill="#e6d3ad", outline="")
            if n:
                cv.create_rectangle(bx1, y + 10, bx1 + (bx2 - bx1) * min(1, n / g.each), y + 22, fill=art.SEAT_TINT[p.color],
                                    outline="")
        mine = sum(1 for h in g.history if h[0] == 0)
        low = 280 + len(g.players) * 72
        cv.create_line(x0 + 18, low, x1 - 18, low, fill="#dccdaa")
        if last := self._last_words():
            cv.create_text(x0 + 18, low + 20, text=last, anchor="w", fill="#3e2723", font=(FONT, self.fs(11)))
        cv.create_text(x0 + 18, low + (44 if last else 20), text=f"你走了 {mine} 步", anchor="w", fill="#6d5648", font=(FONT, self.fs(11)))
        cv.create_text(x0 + 18, 574, text="可以連跳：一路跳到想停的洞再放。\n跳過誰的彈珠都可以。", anchor="nw",
                       fill="#8d6e63", font=(FONT, self.fs(9.5)), width=(x1 - x0 - 30))

    def _last_words(self) -> str:
        """剛才那一步：誰、怎麼走、離家近了多少。"""
        g = self.game
        if not g.history:
            return ""
        seat, frm, to, path = g.history[-1]
        player = g.players[seat]
        how = "走了一格" if path[1] in ck.NEIGHBORS[path[0]] else "跳了一次" if len(path) == 2 else f"連跳 {len(path) - 1} 次"
        nearer = player.progress(to) - player.progress(frm)
        return f"{self.SEAT_NAMES[seat]}剛才{how}" + (f"，前進 {nearer} 排" if nearer > 0 else "")
