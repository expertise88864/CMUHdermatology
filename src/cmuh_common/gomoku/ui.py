# -*- coding: utf-8 -*-
"""五子棋視窗(tkinter)。從主程式「休閒模式」分頁開啟。

對手:電腦(簡單/普通/困難)或兩人輪流下。可選執黑(先下)或執白、規則(自由/標準)、
棋盤 15×15 或 19×19、棋子(木紋/小蟎)。電腦在背景執行緒算棋,不卡主程式;
每一次算棋有自己的編號,開新局或悔棋會讓還在算的結果作廢。
桌面和按鈕列是共用的(`game_window`、`game_table`);對手、規則、棋盤這些設定收在「更多」。
"""
from __future__ import annotations

import logging
import random
import threading
from typing import Any, Optional

from .. import cardart, game_art, game_table, ui_theme
from ..cards.players import FRIENDS
from ..game_review import Review, Turn, gomoku as find_turn
from ..game_window import FONT, ScaledGameWindow, keep_buttons
from . import ai, engine, records

BOARD_X, BOARD_Y, BOARD = 24, 14, 598        # 棋盤圖的左上角和邊長
EDGE = {15: 36, 19: 30}                      # 第一條線離棋盤邊多遠
PANEL_X, PANEL_W = 650, 286
_LIGHT, _QUIET = "#fbf3e2", "#d9c7a8"          # 深木桌上的字
TWO_PLAYER = "two"
LEARNING = 2                                   # 記過這麼多局以前，多說一點
FRIEND, _FACE = FRIENDS[0].name, 1                # 對手是阿急
OPPONENTS = {"easy": "簡單", "normal": "普通", "hard": "困難", TWO_PLAYER: "兩人"}
SIDES = {engine.BLACK: "黑，先下", engine.WHITE: "白，後下"}
RULES = {"free": "五子以上", "exact": "剛好五子"}
THEMES = {
    "wood": {"name": "木紋", "board": "#e2bd83", "line": "#5b3a1e", "black": "#222222", "black_hi": "#565b64",
             "white": "#f7f7f2", "white_hi": "#fffdf6", "edge": "#b3a88f", "last": "#c0572f", "win": "#c0572f",
             "black_deep": "#15171b", "white_deep": "#c9bfab"},
    "mite": {"name": "小蟎", "board": "#f7e3d8", "line": "#c99a83", "black": "#7a4a3a", "black_hi": "#a06a55",
             "white": "#fffaf3", "white_hi": "#ffffff", "edge": "#d8b5a3", "last": "#ff5c8a", "win": "#ff5c8a",
             "black_deep": "#5c3528", "white_deep": "#e2cdbf"},
}
COLOR_NAME = {engine.BLACK: "黑", engine.WHITE: "白"}
HOW = """輪流把棋子放在線的交叉點，先連成五子的人贏，橫、直、斜都算。

五子以上：六子、七子連在一起也算贏。
剛好五子：一定要剛好五子，六子以上不算。

用了「提示」的那一局不列入戰績；中途開新局不算輸。
下到一半按 Esc 收起，下次接著下。

F2 新局　Ctrl+Z 悔棋　F11 全螢幕　Esc 收起"""


def _pick(options: Any, value: Any, default: Any) -> Any:
    return value if value in options else default


class GomokuWindow(ScaledGameWindow):
    BG = "#5a3a20"
    FELT = "wood"
    MORE = True

    def __init__(self, root, *, stats_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="五子棋", game_id="gomoku", records_path=stats_path)
        self.stats_path = stats_path
        self.rng = rng or random.Random()
        self.stats, self._can_save = records.load(stats_path)
        prefs = self.stats.get("prefs") if isinstance(self.stats.get("prefs"), dict) else {}
        # 這一局的設定；改了就開新的一局(棋子的樣子不用)
        self.level: str = _pick(OPPONENTS, prefs.get("opponent"), "easy")
        self.human: int = _pick(SIDES, prefs.get("side"), engine.BLACK)
        self.rule: str = _pick(RULES, prefs.get("rule"), "free")
        self.size: int = _pick(engine.SIZES, prefs.get("size"), engine.SIZES[0])
        self.theme_id: str = _pick(THEMES, prefs.get("theme"), "wood")
        self.settled = False              # 這一局結算過了(recorded 是真的記入戰績)
        self.pet_rewarded = False         # 這一局已經通知過桌面寵物(悔棋重下不再給一次)
        self.thinking = False
        self._think_id = 0                # 每次電腦算棋一個編號;新局/悔棋會讓舊的作廢
        self._board: Optional[tuple] = None          # (大小與外觀, 棋盤圖)
        self._ghost: Optional[int] = None            # 滑鼠停在哪一點
        self._review: Optional[Review] = None
        self.turning: Optional[Turn] = None          # 正在看的關鍵一步
        self.button("新局", self.new_game)
        self.button("提示", self.hint)
        self.button("悔棋", self.undo)
        self._again = self.button("從這一手重下", self.replay)
        self._again.configure(width=13)
        keep_buttons(self.foot)
        self._again.pack_forget()
        self.win.minsize(self.win.minsize()[0] + round(110 * self.kd), self.win.minsize()[1])       # 說明折成兩行就放得下
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.win.bind("<Control-z>", lambda _e: self.undo())
        self.cv.bind("<Motion>", self._motion, add="+")
        self.cv.bind("<Leave>", lambda _e: self._point_at(None), add="+")
        self.new_game()

    def fill_more(self, menu: Any) -> None:
        more = self.more
        more.choices("對手", OPPONENTS, self.level, lambda v: self.set_option(level=v))
        if self.vs_ai:
            more.choices("執子", SIDES, self.human, lambda v: self.set_option(human=v))
        more.choices("怎樣算贏", RULES, self.rule, lambda v: self.set_option(rule=v))
        more.choices("棋盤", {n: f"{n}×{n}" for n in engine.SIZES}, self.size, lambda v: self.set_option(size=v))
        more.choices("棋子", {k: t["name"] for k, t in THEMES.items()}, self.theme_id, self.set_theme)
        menu.add_separator()
        menu.add_command(label="紀錄", command=self.show_records)
        menu.add_command(label="規則", command=lambda: self.show_text("五子棋規則", HOW))

    # ── 設定 ──
    @property
    def theme(self) -> dict:
        return THEMES[self.theme_id]

    @property
    def vs_ai(self) -> bool:
        return self.level != TWO_PLAYER

    def set_option(self, *, level: str = "", human: int = 0, rule: str = "", size: int = 0) -> None:
        self.set_aside()
        self.level, self.human = level or self.level, human or self.human
        self.rule, self.size = rule or self.rule, size or self.size
        self.new_game()

    def set_theme(self, theme: str) -> None:
        self.theme_id = theme
        self._save_prefs()
        self.render()

    def _save_prefs(self) -> None:
        self.stats["prefs"] = {"opponent": self.level, "side": self.human, "rule": self.rule, "size": self.size,
                               "theme": self.theme_id}
        self._save()

    def _save(self) -> None:
        if self._can_save:
            records.save(self.stats_path, self.stats)

    # ── 輸了之後看關鍵的一手 ──
    def show_turning(self) -> None:
        if self._review is not None:
            self.say("正在看這一局…")
            self._review.when_ready(self._show_turn)

    def _show_turn(self, turn: Optional[Turn]) -> None:
        if turn is None:
            self.say("這一局沒有找到明顯的失誤。")
            return
        self.fx.dismiss()
        self.turning = turn
        self._again.pack(side="right", padx=(0, 4))
        self.render()
        self.say(f"第 {turn.ply + 1} 手是關鍵：你下在紅圈，改下綠圈就擋得住。")

    def replay(self) -> None:
        """回到關鍵的那一手接著下；不列入戰績。"""
        if self.turning is None:
            return
        self.game.undo(len(self.game.moves) - self.turning.ply)
        self._stop_review()
        self.hinted, self.recorded, self.settled = True, False, False
        self.render()
        self._after_move()

    def _stop_review(self) -> None:
        if self._review is not None:
            self._review.cancel()
        self._review = self.turning = None
        self._again.pack_forget()

    # ── 對局 ──
    def stop_turn(self) -> None:
        super().stop_turn()
        self._stop_review()
        self._think_id += 1               # 還在算的電腦棋步一律作廢
        self.thinking = False

    def new_game(self) -> None:
        self.set_aside()
        self.stop_turn()
        self.game = engine.Game(self.size, self.rule)
        self.hinted = self.recorded = self.settled = self.pet_rewarded = False
        self.hint_at: Optional[int] = None
        self._ghost: Optional[int] = None            # 滑鼠停在哪一點；換了棋盤大小就不是同一點了
        self._drawn: tuple[Any, int] = (None, 0)     # 上次畫的是哪一局、下了幾手
        self._save_prefs()
        self.render()
        self._after_move()

    # ── 進度：存走過的每一手，接回來時重走一遍 ──
    def taken_up(self) -> bool:
        return self.worth_keeping()                  # 只有阿急先下了一手的不算

    def progress(self) -> Optional[dict]:
        g = self.game
        if not g.moves or g.over:
            return None
        return {"size": g.size, "rule": g.rule, "moves": list(g.moves), "level": self.level, "human": self.human,
                "hinted": self.hinted}

    def progress_note(self) -> str:
        who = f"{FRIEND}．{OPPONENTS[self.level]}" if self.vs_ai else "兩人對下"
        return f"{who}，下了 {len(self.game.moves)} 手"

    def restore(self, state: dict) -> None:
        game = engine.Game(state["size"], state["rule"])
        if state["level"] not in OPPONENTS or state["human"] not in SIDES:
            raise ValueError("設定認不得")
        if not all(game.play(i) for i in state["moves"]) or game.over:
            raise ValueError("棋步對不上")
        self.set_option(level=state["level"], human=state["human"], rule=game.rule, size=game.size)
        self.stop_turn()                            # 其他狀態照新局歸零,再換上原來的棋
        self.game, self.hinted = game, bool(state["hinted"])
        self.render()
        self._after_move()

    def _ai_turn(self) -> bool:
        return self.vs_ai and not self.game.over and self.game.turn != self.human

    def _my_turn(self) -> bool:
        return not (self.game.over or self.thinking or self._ai_turn())

    def _after_move(self) -> None:
        g = self.game
        if g.over:
            self._finish()
        elif self._ai_turn():
            self._think()
        else:
            who = COLOR_NAME[g.turn]
            self.say(self._your_turn(who) if self.vs_ai else f"輪到{who}棋。")

    @property
    def learning(self) -> bool:
        """頭幾局：說清楚怎樣算贏，也提醒快要輸的地方。"""
        return sum(row[k] for row in self.stats["vs"].values() for k in records.RESULTS) < LEARNING

    def worth_keeping(self) -> bool:
        """你在這一局下過了沒有（執白時阿急先下一手）。"""
        return len(self.game.moves) > (self.vs_ai and self.human == engine.WHITE)

    def _your_turn(self, who: str) -> str:
        g = self.game
        if not self.worth_keeping():
            if self._aside:
                return "開了新的一局。按「悔棋」可以回到剛才那一局。"
            if self.learning:
                return f"你是{who}棋，先連成五顆的人贏。點線的交叉點就下。"
        elif self.learning:
            exact, foe = g.rule == "exact", engine.other(self.human)
            if ai.five_points(g.cells, g.size, self.human, exact):
                return "你再一顆就連成五顆了！"
            if ai.five_points(g.cells, g.size, foe, exact):
                return f"小心，{FRIEND}再一顆就連成五顆了，要擋。"
            rows, sure = ai.scored(g.cells, g.size, self.human, exact), ai.SCORE[ai.K_OPEN4]
            if any(row[2] >= sure for row in rows) and not any(row[1] >= sure for row in rows):       # 自己先成四也行的就不催
                return f"{FRIEND}有三顆了，兩頭都空著，先擋一邊。"
        return f"輪到你（{who}）：點棋盤上的交叉點。"

    def play(self, i: int) -> bool:
        """玩家(或兩人對下的任一方)下在 i。"""
        if not self._my_turn() or not self.game.play(i):
            return False
        self.hint_at = self._aside = None
        self.render()
        self._after_move()
        return True

    def _put(self, i: int) -> None:
        self.play(i)

    def _think(self) -> None:
        g = self.game
        self._think_id += 1
        tid = self._think_id
        holder: dict = {}
        self.thinking = True
        self.say(f"{FRIEND}思考中…")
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
            if tid != self._think_id or g is not self.game or len(g.moves) != n_moves:
                return                    # 已經新局/悔棋:這個結果作廢
            if "move" not in holder:
                self.later(30, poll)
                return
            self.thinking = False
            mv = holder["move"]
            if not g.legal(mv):            # 理論上不會發生;保險起見找第一個空點
                mv = next((k for k, c in enumerate(g.cells) if c == engine.EMPTY), -1)
            if mv >= 0:
                g.play(mv)
            self.render()
            self._after_move()

        self.later(30, poll)

    def undo(self) -> None:
        """悔棋:對電腦時退回到上一次輪到你的時候(通常兩手);兩人對下退一手。"""
        g = self.game
        if not self.worth_keeping() and not self.recorded:                  # 這一局還沒動：回到開新局之前那一局
            self.bring_back()
            return
        if self.recorded:
            self.say("這一局已經記入戰績，請開新局。")
            return
        self.stop_turn()
        self.settled = False              # 沒記入戰績的已結束局(用了提示)悔棋後繼續下
        g.undo(1)
        while self.vs_ai and g.moves and g.turn != self.human:
            g.undo(1)
        self.hint_at = None
        self.render()
        self._after_move()

    def hint(self) -> None:
        g = self.game
        if not self._my_turn():
            return
        self.hinted = True
        mv = ai.choose_move(g.cells, g.size, g.turn, g.rule, "hard", rng=self.rng, budget_s=.35)    # 在畫面這邊算，不能讓視窗停太久
        if mv < 0:
            return
        self.hint_at = mv
        self.render()
        self.say("建議下在綠圈（這局不列入戰績）。")

    def _finish(self) -> None:
        g = self.game
        if g.draw:
            text, result = "和局！棋盤下滿了", "draw"
        elif not self.vs_ai:
            text, result = f"{COLOR_NAME[g.winner]}棋獲勝！", ""
        elif g.winner == self.human:
            text, result = "你贏了！", "win"
        else:
            text, result = f"{FRIEND}贏了，再來一局？", "loss"
            row = self.stats["vs"].get(records.record_key(self.level, g.rule), {})
            if self.level != "easy" and not row.get("win") and row.get("loss"):          # 這一級一直輸：說哪裡可以換
                text = f"{FRIEND}贏了。想輕鬆一點，在「更多」可以換成{OPPONENTS['normal' if self.level == 'hard' else 'easy']}。"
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
            self.render()                           # 右邊的戰績換成記完這一局的
        self.say(text)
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
            self._fx_token = g
            self.fx.show(kind, title=title, badges=marks, look=look,
                            detail="棋盤下滿了" if g.draw else f"共 {len(g.moves)} 手")

    # ── 畫面（基準座標）──
    @property
    def _gap(self) -> float:
        return (BOARD - 2 * EDGE[self.game.size]) / (self.game.size - 1)

    def _xy(self, i: int) -> tuple[float, float]:
        x, y = self.game.xy(i)
        edge = EDGE[self.game.size]
        return BOARD_X + edge + x * self._gap, BOARD_Y + edge + y * self._gap

    def cell_at(self, x: float, y: float) -> Optional[int]:
        """基準座標 (x, y) 是哪一點；不在棋盤上是 None。"""
        edge, n = EDGE[self.game.size], self.game.size
        c, r = round((x - BOARD_X - edge) / self._gap), round((y - BOARD_Y - edge) / self._gap)
        return self.game.idx(c, r) if 0 <= c < n and 0 <= r < n else None

    def render_scene(self) -> None:
        t, g, cv = self.theme, self.game, self.cv
        gap = self._gap
        if not self._board_image():
            self._tk_board()
        shown = g.moves[:self.turning.ply] if self.turning is not None else g.moves
        for n_th, i in enumerate(shown):
            item = self._stone(*self._xy(i), gap * .44, engine.WHITE if n_th % 2 else engine.BLACK)
            if i == shown[-1]:
                cv.itemconfigure(item, tags="fresh")
        if self.turning is not None:                # 看關鍵一手：退回那時候的盤面
            for i, colour in ((self.turning.played, "#d32f2f"), (self.turning.better, "#2e7d32")):
                self._stone(*self._xy(i), gap * .44, self.human)
                self._ring(i, gap * .5, colour, 3)
        if shown:
            if self.theme_id == "mite":              # 點在中間會蓋住小蟎的臉
                self._ring(shown[-1], gap * .47, t["last"], 2, tags="fresh")
            else:
                self._ring(shown[-1], gap * .2, t["last"], 2, tags="fresh")
        if g.win_line and self.turning is None:
            (x0, y0), (x1, y1) = self._xy(g.win_line[0]), self._xy(g.win_line[-1])
            cv.create_line(x0, y0, x1, y1, fill=t["win"], width=max(2, round(5 * self.s)), capstyle="round")
        if self.hint_at is not None:
            self._ring(self.hint_at, gap * .45, "#2e7d32", 3, dash=(4, 2))
        if self._my_turn() and self.turning is None:
            for i, stone in enumerate(g.cells):
                if stone == engine.EMPTY:
                    x, y = self._xy(i)
                    self.hit(x - gap / 2, y - gap / 2, x + gap / 2, y + gap / 2, lambda i=i: self._put(i))
        self._side_panel()

    def _ring(self, i: int, r: float, colour: str, width: float, **more: Any) -> None:
        x, y = self._xy(i)
        self.cv.create_oval(x - r, y - r, x + r, y + r, outline=colour, width=max(2, round(width * self.s)), **more)

    def _stars(self) -> tuple[int, ...]:
        return (3, 7, 11) if self.game.size == 15 else (3, 9, 15)

    def _board_image(self) -> bool:
        """貼上木紋棋盤；只留目前大小和外觀的這一張。"""
        t, n = self.theme, self.game.size
        side = max(2, round(BOARD * self.s))
        key = side, n, t["board"]
        if self._board is None or self._board[0] != key:
            try:
                from PIL import ImageTk
                image = game_art.go_board(side, EDGE[n] * self.s, self._gap * self.s, n, self._stars(), t["board"], t["line"])
                self._board = key, ImageTk.PhotoImage(image[0], master=self.cv), image[1]
            except Exception:  # noqa: BLE001 — 沒有 Pillow 時用 Tk 畫
                logging.debug("[五子棋] 棋盤圖畫不出來", exc_info=True)
                return False
        off = self._board[2] / self.s
        self.cv.create_image(BOARD_X - off, BOARD_Y - off, image=self._board[1], anchor="nw")
        return True

    def _tk_board(self) -> None:
        """沒有 Pillow 時的棋盤。"""
        t, cv, n = self.theme, self.cv, self.game.size
        cv.create_rectangle(BOARD_X, BOARD_Y, BOARD_X + BOARD, BOARD_Y + BOARD, fill=t["board"], outline="")
        (x0, y0), (x1, y1) = self._xy(0), self._xy(n * n - 1)
        for k in range(n):
            x, y = self._xy(self.game.idx(k, k))
            cv.create_line(x0, y, x1, y, fill=t["line"])
            cv.create_line(x, y0, x, y1, fill=t["line"])
        for sx in self._stars():
            for sy in self._stars():
                x, y = self._xy(self.game.idx(sx, sy))
                cv.create_oval(x - 4, y - 4, x + 4, y + 4, fill=t["line"], outline="")

    def _stone(self, x: float, y: float, r: float, col: int, ghost: bool = False) -> int:
        """在 (x, y) 畫一顆棋子，回傳畫布上的編號；`ghost` 是滑鼠移過去的預覽。"""
        t, cv = self.theme, self.cv
        black = col == engine.BLACK
        face = ("#fff4ee" if black else "#3a2018") if self.theme_id == "mite" else ""
        image = game_art.stone(max(6, cardart.px(self, 2 * r)), t["black_deep" if black else "white_deep"],
                               t["black_hi" if black else "white_hi"], t["black_deep" if black else "edge"], face, ghost)
        photo = cardart._photos(self).get(image) if image is not None else None
        if photo is not None:
            return cv.create_image(x, y, image=photo)
        fill = t["black"] if black else t["white"]
        if ghost:
            return cv.create_oval(x - r, y - r, x + r, y + r, outline=fill, width=2, dash=(3, 2))
        return cv.create_oval(x - r, y - r, x + r, y + r, fill=fill, outline=t["edge"])

    def _side_panel(self) -> None:
        """右邊：兩個人、第幾手、戰績。設定都在「更多」。"""
        cv, g = self.cv, self.game
        for row, col in enumerate((engine.BLACK, engine.WHITE) if self.human == engine.WHITE else (engine.WHITE, engine.BLACK)):
            self._player(PANEL_X, 34 + row * 104, PANEL_W, col)
        row = self.stats["vs"].get(records.record_key(self.level, g.rule)) if self.vs_ai else None
        tally = f"贏 {row['win']}　輸 {row['loss']}" if row else "還沒有戰績"
        if not self.vs_ai:
            tally = f"兩人下過 {self.stats.get('two_player', 0)} 盤"
        elif row and row["streak"] >= 2:
            tally += f"　{row['streak']} 連勝"
        left = PANEL_X + 16
        for y, text, size, ink in ((270, f"第 {len(g.moves) + (not g.over)} 手", 15, _LIGHT), (300, tally, 11, _QUIET),
                                   (324, f"{RULES[g.rule]}，{g.size}×{g.size}", 11, _QUIET)):
            cv.create_text(left, y, text=text, anchor="w", fill=ink, font=(FONT, self.fs(size), "bold" if size > 12 else "normal"))

    def _player(self, x: float, y: float, w: float, col: int) -> None:
        """黑白兩方各一塊：臉和棋子、是誰、輪到誰；輪到的那一方淡淡亮起來。"""
        g, middle = self.game, y + 44
        wide, tall = cardart.px(self, w), cardart.px(self, 88)
        mine = self.vs_ai and col == self.human
        if not g.over and g.turn == col:
            if not cardart.draw_centred(self, x + w / 2, middle, game_art.glass(wide, tall)):              # 沒有 Pillow
                self.cv.create_rectangle(x, y, x + w, y + 88, outline="#e9bc62")
        if self.vs_ai:                                          # 臉的右下角是牠的棋子
            game_table.portrait(self, x + 16, middle - 28, 0 if mine else _FACE, 56)
            self._stone(x + 64, middle + 20, 11, col)
        else:
            self._stone(x + 44, middle, 21, col)
        name = "你" if mine else FRIEND if self.vs_ai else f"{COLOR_NAME[col]}棋"
        note = "贏了" if g.winner == col else "" if g.over else ("輪到你" if self.vs_ai else "輪到") if g.turn == col and not self._ai_turn() else ""
        if self.vs_ai and not mine:
            note = note or ("思考中…" if self._ai_turn() else OPPONENTS[self.level])
        self.cv.create_text(x + 88, middle - (12 if note else 0), text=name, anchor="w", fill=_LIGHT, font=(FONT, self.fs(15), "bold"))
        self.cv.create_text(x + 88, middle + 15, text=note, anchor="w", fill=_QUIET, font=(FONT, self.fs(11)))

    def scene_ready(self) -> None:
        """剛下的那一顆輕輕落到定位；滑鼠停著的那一點接著顯示預覽。"""
        g, before = self.game, self._drawn
        self._drawn = g, len(g.moves)
        if before == (g, len(g.moves) - 1) and self.turning is None:
            self.slide.come("fresh", 0, -10)
        self._point_at(self._ghost)

    def _point_at(self, i: Optional[int]) -> None:
        self._ghost = i
        self.cv.delete("ghost")
        if i is None or self.fx.active or self.turning is not None or not self._my_turn() or self.game.cells[i] != engine.EMPTY:
            return
        x, y = self._xy(i)
        item = self._stone(x, y, self._gap * .44, self.game.turn, ghost=True)
        self.cv.scale(item, 0, 0, self.s, self.s)
        self.cv.move(item, self.ox, self.oy)
        self.cv.itemconfigure(item, tags="ghost")

    def _motion(self, event: Any) -> None:
        i = self.cell_at((event.x - self.ox) / self.s, (event.y - self.oy) / self.s)
        if i != self._ghost:
            self._point_at(i)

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

    def close(self) -> None:
        self.stop_turn()
        super().close()
