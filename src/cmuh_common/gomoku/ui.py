# -*- coding: utf-8 -*-
"""五子棋視窗(tkinter)。從主程式「休閒模式」分頁開啟。

對手:電腦(簡單/普通/困難)或兩人輪流下。可選執黑(先下)或執白、規則(自由/標準)、
棋盤 15×15 或 19×19、外觀(木紋/小蟎)。電腦在背景執行緒算棋,不卡主程式;
每一次算棋有自己的編號,開新局或悔棋會讓還在算的結果作廢。
"""
from __future__ import annotations

import logging
import random
import threading
from typing import Optional

from .. import cardart, game_art, ui_theme
from ..game_review import Review, Turn, gomoku as find_turn
from ..game_saves import Resumable
from . import ai, engine, records

FONT = "Microsoft JhengHei UI"
PAD = 22
CELL = {15: 30, 19: 25}          # 100% 縮放、預設大小時的格寬;實際大小 × self.z(見 _fit)
ZOOM_DEFAULT = 1.35              # 預設比原本大 35%(使用者 2026-12-08:棋盤太小)
TWO_PLAYER = "two"
OPPONENTS = [("easy", "電腦．簡單"), ("normal", "電腦．普通"), ("hard", "電腦．困難"), (TWO_PLAYER, "兩人對下")]
SIDES = [(engine.BLACK, "執黑（先下）"), (engine.WHITE, "執白（後下）")]
THEMES = {
    "wood": {"name": "木紋", "board": "#e6c48a", "line": "#7a5a2e", "black": "#222222", "black_hi": "#77777c",
             "white": "#f7f7f2", "white_hi": "#ffffff", "edge": "#9a9a9a", "last": "#d32f2f", "win": "#d32f2f",
             "table": "#5a3a20", "black_deep": "#0c0c0e", "white_deep": "#c3bfb4"},
    "mite": {"name": "小蟎", "board": "#f7e3d8", "line": "#c99a83", "black": "#7a4a3a", "black_hi": "#a06a55",
             "white": "#fffaf3", "white_hi": "#ffffff", "edge": "#d8b5a3", "last": "#ff5c8a", "win": "#ff5c8a",
             "table": "#ead0c2", "black_deep": "#5c3528", "white_deep": "#e2cdbf"},
}
COLOR_NAME = {engine.BLACK: "黑", engine.WHITE: "白"}


class GomokuWindow(Resumable):
    game_id = "gomoku"

    def __init__(self, root, *, stats_path: str, rng: Optional[random.Random] = None) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.root = root
        self.stats_path = stats_path
        self.rng = rng or random.Random()
        self.stats, self._can_save = records.load(stats_path)
        prefs = self.stats.get("prefs") if isinstance(self.stats.get("prefs"), dict) else {}
        self.win = tk.Toplevel(root)
        self.win.title("五子棋")
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.minsize(360, 320)               # 視窗不會小到看不到棋盤(外審第 3 輪)
        # 主程式是 DPI 感知:畫布座標是實際像素 → 乘上螢幕縮放,棋盤才不會在高解析螢幕變很小
        try:
            self.kd = max(1.0, float(self.win.tk.call("tk", "scaling")) / (96 / 72))
        except Exception:  # noqa: BLE001
            self.kd = 1.0
        self.z = self.kd * ZOOM_DEFAULT
        self.ox = self.oy = 0.0
        self.game = engine.Game()
        self.hinted = False
        self.recorded = False
        self.settled = False
        self._board: Optional[tuple] = None          # (大小與外觀, 棋盤圖)
        self._settling: Optional[str] = None         # 拉完視窗要換成木紋棋盤的那次排程
        self._settled = False
        self._review: Optional[Review] = None
        self.turning: Optional[Turn] = None          # 正在看的關鍵一步
        self.pet_rewarded = False         # 這一局已經通知過桌面寵物(悔棋重下不再給一次)
        self.thinking = False
        self._think_id = 0                # 每次電腦算棋一個編號;新局/悔棋會讓舊的作廢
        self._poll_id = None
        self._hover = None
        self._hover_items: list = []
        self._hint_item = None
        # 這一局開始時的設定(中途改下拉選單只影響下一局)
        self.level = "normal"
        self.human = engine.BLACK

        top = ttk.Frame(self.win, padding=(8, 6))
        top.pack(fill="x")
        self.opp_box = self._combo(top, "對手", [n for _i, n in OPPONENTS], 9, 0)
        self.side_box = self._combo(top, "我", [n for _c, n in SIDES], 10, 2)
        self.rule_box = self._combo(top, "規則", list(engine.RULES.values()), 22, 4)
        self.size_box = self._combo(top, "棋盤", [f"{s}×{s}" for s in engine.SIZES], 6, 6)
        self.theme_box = self._combo(top, "外觀", [t["name"] for t in THEMES.values()], 5, 8)

        self.cv = tk.Canvas(self.win, highlightthickness=0, bd=0, cursor="hand2")
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Destroy>", lambda _e: self._stop_settling())
        for event in ("<Configure>", "<Map>"):         # 剛顯示出來時大小不會再變,只有 <Map>
            self.cv.bind(event, lambda _e: self._fit())
        self.cv.bind("<Button-1>", self._click)
        self.cv.bind("<Motion>", self._motion)
        self.cv.bind("<Leave>", lambda _e: self._set_hover(None))

        foot = ttk.Frame(self.win, padding=(8, 6))
        foot.pack(fill="x")
        self.msg = ttk.Label(foot, text="", foreground=ui_theme.INK, font=(FONT, 11))
        self.msg.pack(side="left")
        ttk.Button(foot, text="收起 Esc", command=self.hide).pack(side="right")
        ttk.Button(foot, text="紀錄", command=self.show_records).pack(side="right", padx=(0, 4))
        ttk.Button(foot, text="全螢幕", command=self.toggle_fullscreen).pack(side="right", padx=4)
        ttk.Button(foot, text="提示", command=self.hint).pack(side="right", padx=4)
        ttk.Button(foot, text="悔棋", command=self.undo).pack(side="right")
        ttk.Button(foot, text="新局", command=self.new_game).pack(side="right", padx=4)
        self._again = ttk.Button(foot, text="從這一手重下", command=self.replay)
        ttk.Label(self.win, text="F2 新局、Ctrl+Z 悔棋、F11 全螢幕、Esc 收起，下次接著下。用了「提示」的那一局不列入戰績；中途開新局不算輸。",
                  foreground=ui_theme.MUTED, padding=(8, 0, 8, 8)).pack(fill="x")

        self.opp_box.current(self._index([i for i, _n in OPPONENTS], prefs.get("opponent"), 1))
        self.side_box.current(self._index([c for c, _n in SIDES], prefs.get("side"), 0))
        self.rule_box.current(self._index(list(engine.RULES), prefs.get("rule"), 0))
        self.size_box.current(self._index(list(engine.SIZES), prefs.get("size"), 0))
        self.theme_box.current(self._index(list(THEMES), prefs.get("theme"), 0))
        for box in (self.opp_box, self.side_box, self.rule_box, self.size_box):
            box.bind("<<ComboboxSelected>>", lambda _e: self.new_game())
        self.theme_box.bind("<<ComboboxSelected>>", lambda _e: (self._save_prefs(), self._draw()))
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.win.bind("<Control-z>", lambda _e: self.undo())
        self.win.bind("<F11>", lambda _e: self.toggle_fullscreen())
        self.win.bind("<Escape>", lambda _e: self.hide())        # 有人靠近時馬上收起來；離開全螢幕按 F11
        self.new_game()

    def _combo(self, parent, label: str, values: list, width: int, col: int):
        from tkinter import ttk
        ttk.Label(parent, text=label).grid(row=0, column=col, sticky="w")
        box = ttk.Combobox(parent, values=values, state="readonly", width=width)
        box.grid(row=0, column=col + 1, padx=(4, 10))
        return box

    @staticmethod
    def _index(ids, value, default) -> int:
        return ids.index(value) if value in ids else default

    # ── 設定 ──
    @property
    def opponent(self) -> str:
        return OPPONENTS[max(0, self.opp_box.current())][0]

    @property
    def theme(self) -> dict:
        return THEMES[list(THEMES)[max(0, self.theme_box.current())]]

    @property
    def vs_ai(self) -> bool:
        return self.level != TWO_PLAYER

    def _save_prefs(self) -> None:
        self.stats["prefs"] = {"opponent": self.opponent, "side": SIDES[max(0, self.side_box.current())][0],
                               "rule": list(engine.RULES)[max(0, self.rule_box.current())],
                               "size": engine.SIZES[max(0, self.size_box.current())],
                               "theme": list(THEMES)[max(0, self.theme_box.current())]}
        self._save()

    def _save(self) -> None:
        if self._can_save:
            records.save(self.stats_path, self.stats)

    # ── 對局 ──
    # ── 輸了之後看關鍵的一手 ──
    def show_turning(self) -> None:
        if self._review is not None:
            self.msg.configure(text="正在看這一局…")
            self._review.when_ready(self._show_turn)

    def _show_turn(self, turn: Optional[Turn]) -> None:
        if turn is None:
            self.msg.configure(text="這一局沒有找到明顯的失誤。")
            return
        self._fx().dismiss()
        self.turning = turn
        self._again.pack(side="right")
        self._draw()
        self.msg.configure(text=f"第 {turn.ply + 1} 手是關鍵：你下在紅圈，改下綠圈就擋得住。")

    def replay(self) -> None:
        """回到關鍵的那一手接著下；不列入戰績。"""
        if self.turning is None:
            return
        self.game.undo(len(self.game.moves) - self.turning.ply)
        self._stop_review()
        self.hinted, self.recorded, self.settled = True, False, False
        self._draw()
        self._after_move()

    def _stop_review(self) -> None:
        if self._review is not None:
            self._review.cancel()
        self._review = self.turning = None
        self._again.pack_forget()

    def new_game(self) -> None:
        self._fx().dismiss()
        self._stop_review()
        self._think_id += 1               # 還在算的電腦棋步一律作廢
        self.thinking = False
        size = engine.SIZES[max(0, self.size_box.current())]
        rule = list(engine.RULES)[max(0, self.rule_box.current())]
        self.game = engine.Game(size, rule)
        self.level = self.opponent
        self.human = SIDES[max(0, self.side_box.current())][0]
        self.side_box.configure(state="readonly" if self.vs_ai else "disabled")
        self.hinted = False
        self.recorded = False
        self.settled = False
        self.pet_rewarded = False
        self._hover = None
        self._save_prefs()
        self._layout()
        self._draw()
        self._after_move()

    # ── 進度：存走過的每一手，接回來時重走一遍 ──
    def progress(self) -> Optional[dict]:
        g = self.game
        if not g.moves or g.over:
            return None
        return {"size": g.size, "rule": g.rule, "moves": list(g.moves), "level": self.level, "human": self.human,
                "hinted": self.hinted}

    def progress_note(self) -> str:
        return f"{dict(OPPONENTS)[self.level]}，下了 {len(self.game.moves)} 手"

    def restore(self, state: dict) -> None:
        game = engine.Game(state["size"], state["rule"])
        if not all(game.play(i) for i in state["moves"]) or game.over:
            raise ValueError("棋步對不上")
        self.opp_box.current([i for i, _n in OPPONENTS].index(state["level"]))
        self.side_box.current([c for c, _n in SIDES].index(state["human"]))
        self.rule_box.current(list(engine.RULES).index(game.rule))
        self.size_box.current(engine.SIZES.index(game.size))
        self.new_game()                             # 其他狀態照新局歸零,再換上原來的棋
        self._think_id += 1
        self.thinking = False
        self.game, self.hinted = game, bool(state["hinted"])
        self._draw()
        self._after_move()

    def _side(self, z: float) -> float:
        return (PAD * 2 + CELL[self.game.size] * (self.game.size - 1)) * z

    def _auto_sized(self) -> bool:
        """視窗是不是還在自動大小(沒被拖拉放大、沒全螢幕/最大化)。"""
        try:
            if self.fullscreen or self.win.state() == "zoomed":
                return False
            return (abs(self.win.winfo_width() - self.win.winfo_reqwidth()) <= 2
                    and abs(self.win.winfo_height() - self.win.winfo_reqheight()) <= 2)
        except Exception:  # noqa: BLE001
            return True

    def _layout(self) -> None:
        """新局:視窗還是自動大小時才回到預設大小;使用者拉大過、全螢幕就保留(外審第 1 輪)。"""
        auto = self._auto_sized()
        side = int(self._side(self.kd * ZOOM_DEFAULT))
        self.cv.configure(width=side, height=side)
        if auto:
            self.win.geometry("")
        self._fit(redraw=False)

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
            return
        if not on:
            self.win.geometry("")

    def _fit(self, redraw: bool = True) -> None:
        """依畫布實際大小決定棋盤要放多大(拉大視窗、全螢幕都跟著變),並置中。"""
        cw, ch = self.cv.winfo_width(), self.cv.winfo_height()
        if not self.cv.winfo_ismapped() or cw < 2 or ch < 2:   # 還沒顯示出來才用預設;顯示後一律照實際大小
            cw = ch = int(self._side(self.kd * ZOOM_DEFAULT))
        base = self._side(1.0)
        z = min(cw, ch) / base                      # 照實際比例:一定整盤放得下(外審:縮小視窗不能切掉)
        ox, oy = max(0.0, (cw - base * z) / 2), max(0.0, (ch - base * z) / 2)
        if (z, ox, oy) == (self.z, self.ox, self.oy):
            return
        # 點擊判斷與畫面用同一組座標:改了就一定重畫(外審:不能只改座標不重畫,慢慢拖會累積誤差)
        self.z, self.ox, self.oy = z, ox, oy
        if redraw:
            self._draw()

    def _ai_turn(self) -> bool:
        return self.vs_ai and not self.game.over and self.game.turn != self.human

    def _after_move(self) -> None:
        g = self.game
        if g.over:
            self._finish()
            return
        if self._ai_turn():
            self._think()
        else:
            who = COLOR_NAME[g.turn]
            self.msg.configure(text=f"輪到你（{who}）" if self.vs_ai else f"輪到{who}棋")

    def play(self, i: int) -> bool:
        """玩家(或兩人對下的任一方)下在 i。"""
        if self.thinking or self._ai_turn() or not self.game.play(i):
            return False
        self._clear_hint()
        self._draw()
        self._after_move()
        return True

    def _think(self) -> None:
        g = self.game
        self._think_id += 1
        tid = self._think_id
        holder: dict = {}
        self.thinking = True
        self.msg.configure(text="電腦思考中…")
        cells, size, color, rule, level = list(g.cells), g.size, g.turn, g.rule, self.level
        seed = self.rng.randrange(1 << 30)
        n_moves = len(g.moves)

        def work() -> None:
            try:
                holder["move"] = ai.choose_move(cells, size, color, rule, level, rng=random.Random(seed))
            except Exception:  # noqa: BLE001
                logging.warning("[五子棋] 電腦算棋失敗", exc_info=True)
                holder["move"] = -1

        threading.Thread(target=work, name="gomoku-ai", daemon=True).start()

        def poll() -> None:
            self._poll_id = None
            if tid != self._think_id or g is not self.game or len(g.moves) != n_moves:
                return                    # 已經新局/悔棋:這個結果作廢
            if "move" not in holder:
                self._poll_id = self.win.after(30, poll)
                return
            self.thinking = False
            mv = holder["move"]
            if not g.legal(mv):            # 理論上不會發生;保險起見找第一個空點
                mv = next((k for k, c in enumerate(g.cells) if c == engine.EMPTY), -1)
            if mv >= 0:
                g.play(mv)
            self._draw()
            self._after_move()

        self._poll_id = self.win.after(30, poll)

    def undo(self) -> None:
        """悔棋:對電腦時退回到上一次輪到你的時候(通常兩手);兩人對下退一手。"""
        g = self.game
        if not g.moves:
            return
        if self.recorded:
            self.msg.configure(text="這一局已經記入戰績，請開新局")
            return
        self._fx().dismiss()
        self._stop_review()
        self._think_id += 1
        self.thinking = False
        self.settled = False              # 沒記入戰績的已結束局(用了提示)悔棋後繼續下
        if self.vs_ai:
            g.undo(1)
            while g.moves and g.turn != self.human:
                g.undo(1)
        else:
            g.undo(1)
        self._clear_hint()
        self._draw()
        self._after_move()

    def hint(self) -> None:
        g = self.game
        if g.over or self.thinking or self._ai_turn():
            return
        self.hinted = True
        mv = ai.choose_move(g.cells, g.size, g.turn, g.rule, "normal", rng=self.rng)
        if mv < 0:
            return
        self._clear_hint()
        x, y = self._xy(mv)
        r = CELL[g.size] * self.z * .45
        self._hint_item = self.cv.create_oval(x - r, y - r, x + r, y + r, outline="#2e7d32", width=3, dash=(4, 2))
        self.msg.configure(text="建議下在綠圈（這局不列入戰績）")

    def _clear_hint(self) -> None:
        if self._hint_item is not None:
            self.cv.delete(self._hint_item)
            self._hint_item = None

    def _finish(self) -> None:
        g = self.game
        if g.draw:
            text, result = "和局！棋盤下滿了", "draw"
        elif not self.vs_ai:
            text, result = f"{COLOR_NAME[g.winner]}棋獲勝！", ""
        elif g.winner == self.human:
            text, result = "你贏了！", "win"
        else:
            text, result = "電腦贏了，再來一局？", "loss"
        streak, counted_now, first = 0, True, not self.settled
        if not self.settled:
            # settled:這一局結束只結算一次;recorded:真的記入戰績了(之後不能悔棋)。
            # [外審 第 2 批 P3] 用了提示不列入戰績 → 可以悔棋繼續下。
            self.settled = True
            if self.vs_ai:
                counted = records.add_result(self.stats, self.level, g.rule, result, hinted=self.hinted)
                self.recorded = counted
                streak = 0
                counted_now = bool(counted)
                if counted and result == "win":
                    row = self.stats["vs"][records.record_key(self.level, g.rule)]
                    streak = row["streak"]
                    if row["streak"] >= 2:
                        text += f"　{row['streak']} 連勝"
                elif not counted:
                    text += "（用了提示，不列入戰績）"
                if result == "win" and not self.pet_rewarded:   # 桌面寵物有開就一起慶祝(每局一次)
                    self.pet_rewarded = True
                    from .. import fun_events
                    fun_events.emit("gomoku", counted=bool(counted), level=self.level, streak=streak)
                elif result == "loss":
                    from .. import fun_events
                    fun_events.emit("gomoku", result="loss")
            else:
                records.add_two_player(self.stats)
                self.recorded = True
            self._save()
        self.msg.configure(text=text)
        if first:                                   # 勝負演出(使用者 2026-12-09):每局一次
            if not self.vs_ai and not g.draw:
                kind, title = "win", f"{COLOR_NAME[g.winner]}棋獲勝！"
            else:
                kind = result or "draw"
                title = {"win": "五子連珠！", "loss": "被連成五子", "draw": "和局"}[kind]
            marks = [f"連勝 ×{streak}"] if streak >= 2 else []
            if self.vs_ai and counted_now:
                from .. import game_feats
                marks += game_feats.settle(self, kind)
            look = None
            if self.vs_ai and kind == "loss":
                moves, size, rule, human = list(g.moves), g.size, g.rule, self.human
                self._review = Review(self.win, lambda: find_turn(moves, size, rule, human))
                look = "看關鍵一手", self.show_turning
            if self.vs_ai and not counted_now:
                marks.append("提示局・不列入戰績")
            self._fx().show(kind, title=title, badges=marks, look=look,
                            detail="棋盤下滿了" if g.draw else f"共 {len(g.moves)} 手")

    # ── 畫面 ──
    def _xy(self, i: int) -> tuple:
        c, pad = CELL[self.game.size] * self.z, PAD * self.z
        x, y = self.game.xy(i)
        return self.ox + pad + x * c, self.oy + pad + y * c

    def cell_at(self, px: float, py: float) -> Optional[int]:
        c, pad = CELL[self.game.size] * self.z, PAD * self.z
        x, y = round((px - self.ox - pad) / c), round((py - self.oy - pad) / c)
        if not (0 <= x < self.game.size and 0 <= y < self.game.size):
            return None
        cx, cy = self.ox + pad + x * c, self.oy + pad + y * c
        if abs(px - cx) > c * .5 or abs(py - cy) > c * .5:
            return None
        return self.game.idx(x, y)

    def _draw(self) -> None:
        t, g, cv = self.theme, self.game, self.cv
        z, n = self.z, g.size
        c, pad, ox, oy = CELL[g.size] * z, PAD * z, self.ox, self.oy
        cv.delete("all")
        self._hint_item = None
        side = pad * 2 + c * (n - 1)
        cv.configure(bg=t["table"])
        cardart._photos(self).new_frame()
        stars = (3, 7, 11) if n == 15 else (3, 9, 15)
        if not self._board_image(round(side), pad, c, stars):
            cv.create_rectangle(ox, oy, ox + side, oy + side, fill=t["board"], outline="")
            lw = max(1, round(z * .8))
            for k in range(n):
                a = pad + k * c
                cv.create_line(ox + pad, oy + a, ox + pad + c * (n - 1), oy + a, fill=t["line"], width=lw)
                cv.create_line(ox + a, oy + pad, ox + a, oy + pad + c * (n - 1), fill=t["line"], width=lw)
            sr = 3 * z
            for sx in stars:
                for sy in stars:
                    x, y = ox + pad + sx * c, oy + pad + sy * c
                    cv.create_oval(x - sr, y - sr, x + sr, y + sr, fill=t["line"], outline="")
        shown = g.moves[:self.turning.ply] if self.turning is not None else g.moves
        for n_th, i in enumerate(shown):
            self._stone(i, engine.WHITE if n_th % 2 else engine.BLACK)
        if self.turning is not None:                # 看關鍵一手：退回那時候的盤面
            for i, colour in ((self.turning.played, "#d32f2f"), (self.turning.better, "#2e7d32")):
                self._stone(i, self.human)
                x, y = self._xy(i)
                r = c * .5
                cv.create_oval(x - r, y - r, x + r, y + r, outline=colour, width=max(3, round(3 * z)))
        if shown:
            x, y = self._xy(shown[-1])
            lr = 4 * self.z
            cv.create_oval(x - lr, y - lr, x + lr, y + lr, fill=t["last"], outline="")
        if g.win_line and self.turning is None:
            (x0, y0), (x1, y1) = self._xy(g.win_line[0]), self._xy(g.win_line[-1])
            cv.create_line(x0, y0, x1, y1, fill=t["win"], width=max(2, round(4 * self.z)), capstyle="round")
        self._hover_items = []                      # delete("all") 已經清掉
        self._set_hover(self._hover)
        self._fx().redraw()                         # 勝負演出放回最上層

    def _board_image(self, side: int, pad: float, gap: float, stars: tuple[int, ...]) -> bool:
        """貼上木紋棋盤；只留目前大小和外觀的這一張。拉視窗時先用 Tk 畫，停下來才換。"""
        t, n = self.theme, self.game.size
        key = side, n, t["board"]
        if self._board is None or self._board[0] != key:
            if self._board is not None and self._board[0][1:] == key[1:] and not self._settled:      # 只是大小變了：還在拉
                self._stop_settling()
                self._settling = self.cv.after(80, self._settle)
                return False
            try:
                from PIL import ImageTk
                self._board = key, ImageTk.PhotoImage(game_art.go_board(side, pad, gap, n, stars, t["board"], t["line"]), master=self.cv)
            except Exception:  # noqa: BLE001 — 沒有 Pillow 時用 Tk 畫
                logging.debug("[五子棋] 棋盤圖畫不出來", exc_info=True)
                return False
        self.cv.create_image(self.ox, self.oy, image=self._board[1], anchor="nw")
        return True

    def _settle(self) -> None:
        self._settling, self._settled = None, True
        try:
            self._draw()
        finally:
            self._settled = False

    def _stop_settling(self) -> None:
        if self._settling is not None:
            self.cv.after_cancel(self._settling)
            self._settling = None

    def _fx(self):
        """一局結束的勝負演出(game_fx);第一次用到才建立。"""
        fx = getattr(self, "_result_fx", None)
        if fx is None:
            from ..game_fx import ResultFx
            fx = self._result_fx = ResultFx(self.win, self.cv, on_again=self.new_game)
        return fx

    def _stone(self, i: int, col: int, ghost: bool = False) -> list:
        t, cv = self.theme, self.cv
        x, y = self._xy(i)
        r = CELL[self.game.size] * self.z * .44
        fill = t["black"] if col == engine.BLACK else t["white"]
        hi = t["black_hi"] if col == engine.BLACK else t["white_hi"]
        face = ("#3a2018" if col == engine.WHITE else "#fff4ee") if self.theme is THEMES["mite"] else ""
        d = max(6, round(2 * r))
        dark = t["black_deep"] if col == engine.BLACK else t["white_deep"]
        image = game_art.stone(d, dark, hi, t["edge"] if col == engine.WHITE else t["black_deep"], face, ghost)
        photo = cardart._photos(self).get(image) if image is not None else None
        if photo is not None:
            return [cv.create_image(x, y, image=photo)]
        if ghost:                                   # 滑鼠移過去的預覽:虛線圈
            return [cv.create_oval(x - r, y - r, x + r, y + r, outline=fill, width=2, dash=(3, 2))]
        items = [cv.create_oval(x - r, y - r, x + r, y + r, fill=fill, outline=t["edge"])]
        items.append(cv.create_oval(x - r * .55, y - r * .65, x - r * .05, y - r * .25, fill=hi, outline=""))
        if self.theme is THEMES["mite"]:          # 小蟎:棋子畫成圓滾滾的小臉
            eye = "#3a2018" if col == engine.WHITE else "#fff4ee"
            for dx in (-.3, .3):
                ex = x + r * dx
                er = r * .13
                items.append(cv.create_oval(ex - er, y - er * .5, ex + er, y + er * 1.5, fill=eye, outline=""))
            items.append(cv.create_oval(x - r * .62, y + r * .2, x - r * .32, y + r * .42, fill="#ff9aa8", outline=""))
            items.append(cv.create_oval(x + r * .32, y + r * .2, x + r * .62, y + r * .42, fill="#ff9aa8", outline=""))
        return items

    def _set_hover(self, i: Optional[int]) -> None:
        self._hover = i
        for it in self._hover_items:
            self.cv.delete(it)
        self._hover_items = []
        g = self.game
        if i is None or g.over or self.thinking or self._ai_turn() or g.cells[i] != engine.EMPTY:
            return
        self._hover_items = self._stone(i, g.turn, ghost=True)

    def _motion(self, e) -> None:
        if self._fx().active:
            return
        i = self.cell_at(e.x, e.y)
        if i != self._hover:
            self._set_hover(i)

    def _click(self, e) -> None:
        if self._fx().click(e.x, e.y):              # 勝負演出在畫面上:先給它
            return
        i = self.cell_at(e.x, e.y)
        if i is not None:
            self.play(i)

    # ── 戰績 ──
    def show_records(self) -> None:
        import tkinter as tk
        from tkinter import ttk
        top = tk.Toplevel(self.win)
        top.title("五子棋戰績")
        top.transient(self.win)
        top.bind("<Escape>", lambda _e: self.hide())
        frm = ttk.Frame(top, padding=12)
        frm.pack(fill="both", expand=True)
        heads = ("對手", "規則", "勝", "敗", "和", "勝率", "目前連勝", "最多連勝")
        for col, h in enumerate(heads):
            ttk.Label(frm, text=h, font=(FONT, 10, "bold")).grid(row=0, column=col, padx=6, sticky="w")
        row_no = 1
        for level, level_name in ai.LEVELS.items():
            for rule, rule_name in engine.RULES.items():
                row = self.stats["vs"].get(records.record_key(level, rule))
                if not row:
                    continue
                games = row["win"] + row["loss"] + row["draw"]
                rate = f"{row['win'] * 100 // games}%" if games else "-"
                vals = (level_name, rule_name.split("（")[0], row["win"], row["loss"], row["draw"], rate,
                        row["streak"], row["best_streak"])
                for col, v in enumerate(vals):
                    ttk.Label(frm, text=str(v)).grid(row=row_no, column=col, padx=6, sticky="w")
                row_no += 1
        if row_no == 1:
            ttk.Label(frm, text="還沒有對電腦下完的棋局").grid(row=1, column=0, columnspan=len(heads), sticky="w")
            row_no = 2
        ttk.Label(frm, text=f"兩人對下：{self.stats.get('two_player', 0)} 盤", foreground=ui_theme.MUTED).grid(
            row=row_no, column=0, columnspan=len(heads), sticky="w", pady=(8, 0))
        ttk.Button(frm, text="關閉", command=top.destroy).grid(row=row_no + 1, column=0, columnspan=len(heads),
                                                              pady=(8, 0))

    # ── 視窗 ──
    def exists(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except Exception:  # noqa: BLE001
            return False

    def close(self) -> None:
        self._fx().dismiss()
        self._think_id += 1
        self.thinking = False
        try:
            self.win.destroy()
        except Exception:  # noqa: BLE001
            pass
