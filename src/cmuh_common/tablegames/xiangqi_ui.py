# -*- coding: utf-8 -*-
"""象棋視窗(使用者 2026-12-08)。點自己的棋子會標出能走的位置,再點目的地。

你執紅先下或執黑(棋盤會轉成你在下方);電腦在背景執行緒想棋,不卡主程式。
每一次想棋有編號,悔棋或開新局會讓還在想的結果作廢。超過 300 手算和棋。
"""
from __future__ import annotations

import random
import threading
from typing import Callable, Optional

from .. import cardart, game_art, game_options, game_table
from ..cards.players import FRIENDS
from ..game_review import Review, Turn, xiangqi as find_turn
from ..game_window import FONT, ScaledGameWindow, keep_buttons
from . import xiangqi as xq

GAP = 57
X0, Y0 = 74, 61.5
ROW = 26                         # 棋譜一行多高
FRIEND, _FACE = FRIENDS[1].name, 2                # 對手是老穩
BOARD_M = 45.5                   # 木紋棋盤四周的邊：邊上的子不會壓到木框；上下和右邊的面板切齊


class XiangqiWindow(ScaledGameWindow):
    BG = "#e9d3a6"
    SAVE_FIELDS = ("game", "level", "human", "hinted")
    SAVE_TYPES = (xq.Game,)
    FELT = "wood"                                  # 木頭桌面 + 木紋棋盤、木頭棋子(cardart)
    FX_TITLES = {"win": "絕殺！", "loss": "被將死了", "draw": "和棋"}

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="象棋", game_id="xiangqi", records_path=records_path)
        self.rng = rng or random.Random()
        self.button("規則", lambda: self.show_text("象棋規則", xq.RULES))
        self.button("提示", self.hint)
        self.button("悔棋", self.undo)
        self.button("新局", self.new_game)
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.win.bind("<Control-z>", lambda _e: self.undo())
        self.win.bind("<Left>", lambda _e: self.step(-1))
        self.win.bind("<Right>", lambda _e: self.step(1))
        self.peek: Optional[int] = None              # 正在回頭看第幾手之後的盤面；None 是現在
        self._notes: tuple[Optional[xq.Game], list, list] = (None, [], [])        # 寫好的棋譜：哪一局、走了哪些、寫法
        self._shown: tuple[Optional[xq.Game], int] = (None, 0)       # 上次畫的是哪一局、走了幾步
        self.level, self.human = game_options.level(records_path, "xiangqi", xq.LEVELS), xq.RED
        self._review: Optional[Review] = None
        self.turning: Optional[Turn] = None          # 正在看的關鍵一步
        self._again = self.button("從這一步重下", self.replay)
        self._again.configure(width=13)
        keep_buttons(self.foot)
        self._again.pack_forget()
        self.think_id = 0
        self.thinking = False
        self.new_game()

    def new_game(self) -> None:
        self.cancel()
        self._stop_review()
        self.think_id += 1
        self.thinking = False
        self.game = xq.Game(self.human, self.level, random.Random(self.rng.randrange(1 << 30)))
        self.sel: Optional[int] = None
        self.peek = None
        self.hint_mv: Optional[tuple] = None
        self.hinted = False
        self.recorded = False
        self.render()
        self._next()

    def stop_turn(self) -> None:
        super().stop_turn()
        self._stop_review()
        self.think_id += 1
        self.thinking = False

    def resumed(self) -> None:
        self.sel, self.hint_mv, self.peek, self.recorded = None, None, None, False
        self.render()
        self._next()

    def started(self) -> bool:
        return bool(self.game.history)

    def progress_note(self) -> str:
        return f"第 {len(self.game.history) // 2 + 1} 回合，{ {'easy': '簡單', 'hard': '困難'}.get(self.level, '普通') }"

    def set_option(self, level: Optional[str] = None, human: Optional[int] = None) -> None:
        if level:
            self.level = level
            game_options.set_level(self.records_path, "xiangqi", level)
        if human:
            self.human = human
        self.new_game()

    # ── 流程 ──
    def _next(self) -> None:
        g = self.game
        if g.over:
            res = "draw" if g.drawn else ("win" if g.winner == self.human else "loss")
            if res == "loss" and self._review is None:
                moves, human = [move for move, _taken in g.history], self.human
                self._review = Review(self.win, lambda: find_turn(moves, human))
            if not self.hinted:
                self.record(res)
            else:
                self.end_fx(res, badges=["提示局・不列入戰績"])
            self.say({"win": "你贏了！", "loss": f"{FRIEND}贏了，再來一局？", "draw": "超過 300 手，和棋。"}[res]
                     + ("（用了提示，不列入戰績）" if self.hinted else "") + "（F2 新局）")
            return
        check = "　將軍！" if xq.in_check(g.board, g.turn) else ""
        if g.turn == self.human:
            self.say("輪到你：點自己的棋子，再點要去的位置。" + check)
            return
        self.say(f"{FRIEND}思考中…" + check)
        self.thinking = True
        tid = self.think_id
        holder: dict = {}
        snap = xq.Game(self.human, self.level, random.Random(self.rng.randrange(1 << 30)))
        snap.board, snap.turn = list(g.board), g.turn

        def work() -> None:
            holder["mv"] = snap.suggest()
        threading.Thread(target=work, name="xiangqi-ai", daemon=True).start()

        def poll() -> None:
            if tid != self.think_id:
                return
            if "mv" not in holder:
                self.later(60, poll)
                return
            self.thinking = False
            if holder["mv"] is not None:
                g.play(holder["mv"])
            self.peek = None
            self.render()
            self._next()
        self.later(60, poll)

    # ── 輸了之後看關鍵的一步 ──
    def look_back(self) -> tuple[str, Callable[[], None]]:
        return "看關鍵一步", self.show_turning

    def show_turning(self) -> None:
        if self._review is not None:
            self.say("正在看這一局…")
            self._review.when_ready(self._show_turn)

    def _show_turn(self, turn: Optional[Turn]) -> None:
        if turn is None:
            self.say("這一局沒有明顯的失誤，是慢慢被磨掉的。")
            return
        self.fx.dismiss()
        self.turning, self.peek = turn, None
        self._again.pack(side="right", padx=(0, 4))
        self.render()
        self.say(f"第 {turn.ply // 2 + 1} 回合是關鍵：你走了紅色那一步，改走綠色會好很多。")

    def replay(self) -> None:
        """回到關鍵的那一步接著下；不列入戰績。"""
        turn, g = self.turning, self.game
        if turn is None:
            return
        while len(g.history) > turn.ply:
            g.undo()
        self._stop_review()
        self.peek = None
        self.hinted, self.recorded = True, False
        self.touch()
        self.render()
        self._next()

    def _stop_review(self) -> None:
        if self._review is not None:
            self._review.cancel()
        self._review = self.turning = None
        self._again.pack_forget()

    # ── 棋譜：回頭看某一手之後的盤面 ──
    def look_at(self, ply: Optional[int]) -> None:
        """`ply` 手之後的盤面；看到最後一手就是現在。只是看，不影響正在下的這一局。"""
        total = len(self.game.history)
        ply = None if ply is None or ply >= total else max(0, ply)
        if ply == self.peek or self.turning is not None:
            return
        self.peek, self.sel, self.hint_mv = ply, None, None
        self.render()
        if ply is not None:
            self.say(f"回頭看{f'第 {(ply + 1) // 2} 回合' if ply else '開局'}。左右鍵換步，點棋盤回到現在。")
        elif not self.game.over:
            self.say(f"{FRIEND}思考中…" if self.thinking else "輪到你：點自己的棋子，再點要去的位置。")
        else:
            self.say("這一局已經結束（F2 新局）。")

    def step(self, by: int) -> None:
        now = len(self.game.history) if self.peek is None else self.peek
        if self.game.history:
            self.look_at(now + by)

    def _board_after(self, ply: int) -> list:
        board = xq.initial()
        for move, _taken in self.game.history[:ply]:
            board = xq.apply(board, move)
        return board

    def click_point(self, i: int) -> None:
        if self.peek is not None:
            self.look_at(None)
            return
        g = self.game
        if g.over or self.thinking or g.turn != self.human:
            return
        if self.sel is not None and (self.sel, i) in g.moves():
            g.play((self.sel, i))
            self.sel, self.hint_mv = None, None
            self.render()
            self._next()
            return
        self.sel = i if xq.side(g.board[i]) == self.human else None
        self.render()

    def undo(self) -> None:
        g = self.game
        if not g.history or self.recorded:
            return
        self._stop_review()
        self.fx.dismiss()                          # 提示局結束後悔棋:收掉(含還沒出現的)勝負演出(外審第 1 輪)
        self.think_id += 1
        self.thinking = False
        g.undo()
        while g.history and g.turn != self.human:
            g.undo()
        self.sel = self.hint_mv = self.peek = None
        self.render()
        self._next()

    def hint(self) -> None:
        g = self.game
        if g.over or self.thinking or g.turn != self.human:
            return
        self.peek = None
        self.hint_mv = g.suggest("hard" if g.level == "hard" else "normal")       # 跟對手一樣強，不會越幫越忙
        self.hinted = True
        self.render()
        self.say("建議走綠色框的那一步（這局不列入戰績）。")

    # ── 畫面 ──
    def _xy(self, i: int) -> tuple:
        x, y = i % xq.W, i // xq.W
        if self.human == xq.BLACK:                 # 執黑:轉 180 度,你在下方
            x, y = xq.W - 1 - x, xq.H - 1 - y
        return X0 + x * GAP, Y0 + y * GAP

    def render_scene(self) -> None:
        cv, g = self.cv, self.game
        x1, y1 = X0 + 8 * GAP, Y0 + 9 * GAP
        hifi = cardart.draw_xiangqi_board(self, X0 - BOARD_M, Y0 - BOARD_M, GAP * self.s, BOARD_M * self.s,
                                          max(1, round(2 * self.s / 1.5)))   # 木紋棋盤(格線、九宮、角標、楚河漢界)
        if not hifi:
            self._tk_board(x1, y1)
        targets = {t for f, t in g.moves() if f == self.sel} if self.sel is not None else set()
        board, last = g.board, g.history[-1][0] if g.history else None
        if self.turning is not None:                   # 看關鍵一步：退回那時候的盤面
            board, last = self._board_after(self.turning.ply), None
        elif self.peek is not None:
            board, last = self._board_after(self.peek), g.history[self.peek - 1][0] if self.peek else None
        r = GAP * .43
        for i, p in enumerate(board):
            x, y = self._xy(i)
            if p:
                s = xq.side(p)
                hl = "#2e7d32" if self.hint_mv and i == self.hint_mv[0] else \
                    ("#1565c0" if i == self.sel else ("#ff8f00" if last and i == last[1] else None))
                d = cardart.px(self, 2 * r)
                if hifi and cardart.draw_image(self, x - r, y - r,
                                               cardart.xiangqi_piece(xq.NAMES[s][abs(p)], s == xq.RED, d), d):
                    if last and i == last[1]:
                        cv.itemconfigure(cv.find_all()[-1], tags="fresh")
                    if hl:                             # 選取／上一步／提示:外圈發亮
                        cv.create_oval(x - r - 3, y - r - 3, x + r + 3, y + r + 3, outline=hl, width=4)
                else:
                    cv.create_oval(x - r, y - r, x + r, y + r, fill="#fff6e0", outline=hl or "#5d4037", width=4)
                    cv.create_oval(x - r * .82, y - r * .82, x + r * .82, y + r * .82, outline="#c9a46a", width=1)
                    cv.create_text(x, y, text=xq.NAMES[s][abs(p)], fill="#c62828" if s == xq.RED else "#1d1d1d",
                                   font=(FONT, self.fs(17), "bold"))
            if i in targets:
                cv.create_oval(x - 9, y - 9, x + 9, y + 9, fill="#43a047", outline="#e8f5e9", width=2)
            if self.hint_mv and i == self.hint_mv[1]:
                cv.create_rectangle(x - r, y - r, x + r, y + r, outline="#2e7d32", width=3, dash=(4, 2))
            if last and i == last[0]:
                cv.create_rectangle(x - 8, y - 8, x + 8, y + 8, outline="#ff8f00", width=2)
            self.hit(x - GAP / 2, y - GAP / 2, x + GAP / 2, y + GAP / 2, lambda i=i: self.click_point(i))
        if self.turning is not None:
            self._arrow(self.turning.played, "#d32f2f")
            self._arrow(self.turning.better, "#2e7d32")
        self._side_panel()

    def _arrow(self, move: tuple[int, int], colour: str) -> None:
        (x0, y0), (x1, y1) = self._xy(move[0]), self._xy(move[1])
        far = max(1.0, ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5)
        dx, dy = (x1 - x0) / far * GAP * .43, (y1 - y0) / far * GAP * .43
        x0, y0, x1, y1 = x0 + dx, y0 + dy, x1 - dx, y1 - dy      # 從棋子邊緣畫到棋子邊緣，不蓋住字
        width = round(6 * self.s)
        self.cv.create_line(x0, y0, x1, y1, fill=colour, width=width, arrow="last", arrowshape=(width * 3, width * 4, width * 1.5))

    def _tk_board(self, x1: float, y1: float) -> None:
        """沒有 Pillow 時的棋盤(原本的 Tk 畫法)。"""
        cv = self.cv
        cv.create_rectangle(X0 - 24, Y0 - 24, x1 + 24, y1 + 24, fill="#f3dfb5", outline="#7a5a2e", width=3)
        for r in range(10):
            cv.create_line(X0, Y0 + r * GAP, x1, Y0 + r * GAP, fill="#7a5a2e", width=2)
        for c in range(9):
            if c in (0, 8):
                cv.create_line(X0 + c * GAP, Y0, X0 + c * GAP, y1, fill="#7a5a2e", width=2)
            else:
                cv.create_line(X0 + c * GAP, Y0, X0 + c * GAP, Y0 + 4 * GAP, fill="#7a5a2e", width=2)
                cv.create_line(X0 + c * GAP, Y0 + 5 * GAP, X0 + c * GAP, y1, fill="#7a5a2e", width=2)
        for top in (Y0, Y0 + 7 * GAP):           # 九宮斜線
            cv.create_line(X0 + 3 * GAP, top, X0 + 5 * GAP, top + 2 * GAP, fill="#7a5a2e", width=2)
            cv.create_line(X0 + 5 * GAP, top, X0 + 3 * GAP, top + 2 * GAP, fill="#7a5a2e", width=2)
        cv.create_text(X0 + 2 * GAP, Y0 + 4.5 * GAP, text="楚　河", fill="#7a5a2e", font=(FONT, self.fs(18), "bold"))
        cv.create_text(X0 + 6 * GAP, Y0 + 4.5 * GAP, text="漢　界", fill="#7a5a2e", font=(FONT, self.fs(18), "bold"))

    def _side_panel(self) -> None:
        g = self.game
        x, wide = 620, 312
        game_art.draw_panel(self, x - 20, 16, wide, 604)
        game_table.heading(self, x, 48, "對手")
        for k, (lv, name) in enumerate(xq.LEVELS.items()):
            game_table.button(self, x + k * 92, 68, 84, 40, name, lambda lv=lv: self.set_option(level=lv), on=lv == self.level)
        game_table.heading(self, x, 144, "執子")
        for k, (sd, name) in enumerate(((xq.RED, "紅，先下"), (xq.BLACK, "黑，後下"))):
            game_table.button(self, x + k * 138, 164, 130, 40, name, lambda sd=sd: self.set_option(human=sd), on=sd == self.human)
        taken: dict[int, list[str]] = {xq.RED: [], xq.BLACK: []}
        for _mv, cap in g.history[:self.peek]:
            if cap:
                taken[xq.side(cap)].append(xq.NAMES[xq.side(cap)][abs(cap)])
        for row, side in enumerate((-self.human, self.human)):                    # 上面是老穩，下面是你，跟棋盤一樣
            self._player(x, 220 + row * 72, wide - 40, side, taken[-side])
        self._record_list(x, 384, wide - 40)

    def _player(self, x: float, y: float, wide: float, side: int, taken: list[str]) -> None:
        """一方一列：是誰、吃掉對方哪些子；輪到的那一方有框。"""
        cv, g, mine = self.cv, self.game, side == self.human
        if not g.over and g.turn == side and self.peek is None:
            game_art.draw_panel(self, x - 8, y, wide + 16, 66, "#fffaf0", "#fbeccb", "#d4a14a")
        game_table.portrait(self, x, y + 10, 0 if mine else _FACE, 46)
        cv.create_text(x + 56, y + 16, text="你" if mine else FRIEND, anchor="w", fill="#3e2723", font=(FONT, self.fs(11.5), "bold"))
        cv.create_text(x + wide, y + 16, text="紅方" if side == xq.RED else "黑方", anchor="e",
                       fill="#a3271f" if side == xq.RED else "#5d4b3a", font=(FONT, self.fs(10)))
        if not taken:
            cv.create_text(x + 56, y + 44, text="還沒有吃子", anchor="w", fill="#8a745a", font=(FONT, self.fs(10)))
        size, step = 26, min(27.0, (wide - 56 - 26) / max(1, len(taken) - 1))      # 吃多了就疊起來
        d = cardart.px(self, size)
        for k, name in enumerate(taken):
            left = x + 56 + k * step
            if not cardart.draw_image(self, left, y + 31, cardart.xiangqi_piece(name, side != xq.RED, d), d):
                cv.create_text(left + size / 2, y + 44, text=name, fill="#c62828" if side != xq.RED else "#1d1d1d", font=(FONT, self.fs(12)))

    def _record_list(self, x: float, y: float, wide: float) -> None:
        """棋譜：一行一回合，點一步就看那時候的盤面。"""
        cv, moves = self.cv, [mv for mv, _taken in self.game.history]
        game_table.heading(self, x, y, "棋譜")
        if not moves:
            cv.create_text(x, y + 28, text="每一步會記在這裡，點一步可以回頭看。", anchor="w", fill="#8a745a", font=(FONT, self.fs(10)))
            return
        if self._notes[0] is not self.game or self._notes[1][:len(moves)] != moves or len(self._notes[2]) < len(moves):
            board, written = xq.initial(), []
            for mv in moves:
                written.append(xq.notation(board, mv))
                board = xq.apply(board, mv)
            self._notes = self.game, moves, written
        written = self._notes[2]
        at = len(moves) if self.peek is None else self.peek
        rows, fit = (len(moves) + 1) // 2, int((604 - y - 14) // ROW)
        first = max(0, min(rows - fit, max(0, (at - 1) // 2) - fit // 2 if self.peek is not None else rows - fit))
        for n in range(first, min(rows, first + fit)):
            middle = y + 28 + (n - first) * ROW
            cv.create_text(x + 24, middle, text=str(n + 1), anchor="e", fill="#8a745a", font=(FONT, self.fs(10)))
            for k in (0, 1):
                ply = n * 2 + k
                if ply >= len(moves):
                    break
                left, on = x + 36 + k * 112, ply + 1 == at
                box = left, middle - ROW / 2 + 1, left + 104, middle + ROW / 2 - 1
                if on:
                    cv.create_rectangle(*box, fill="#e9d6b0", outline="")
                else:
                    tag = f"light{len(self.hits)}"
                    cv.create_rectangle(*box, fill="#f2e6cb", outline="", state="hidden", tags=tag)
                    self.hover.light(box, tag)
                cv.create_text(left + 10, middle, text=written[ply], anchor="w", fill="#a3271f" if k == 0 else "#2b2420",
                               font=(FONT, self.fs(11), "bold" if on else "normal"))
                self.hit(*box, lambda ply=ply: self.look_at(ply + 1))

    def scene_ready(self) -> None:
        """剛走的棋子從原來的位置滑過去。"""
        g = self.game
        game, before = self._shown
        self._shown = g, len(g.history)
        if game is g and len(g.history) == before + 1 and self.turning is None and self.peek is None:
            (start, end), _taken = g.history[-1]
            (x0, y0), (x1, y1) = self._xy(start), self._xy(end)
            self.cv.tag_raise("fresh")
            self.slide.come("fresh", x0 - x1, y0 - y1)
