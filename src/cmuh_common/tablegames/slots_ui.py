# -*- coding: utf-8 -*-
"""拉霸視窗(使用者 2026-12-08)。只用虛擬代幣;代幣存在 settings/slots.json,不夠押時隔天補 500 枚。"""
from __future__ import annotations

import logging
import random
from datetime import date
from typing import Callable, Optional

from .. import cardart, fun_events, game_art, game_feats
from ..game_window import FONT, ScaledGameWindow
from . import slots

SYMBOL_COLOR = {"7": "#e53935", "小蟎": "#d9826a", "BAR": "#263238", "鈴鐺": "#f9a825", "星星": "#fbc02d",
                "櫻桃": "#c2185b"}
SPIN_FRAMES = 22
FRAME_MS = 45
STOP_GAP = 5                                       # 右邊的轉輪晚幾格才停
REEL, ROW = (148, 216), 118


class SlotsWindow(ScaledGameWindow):
    FX = False                                     # 每轉一次都記一筆:演出在轉輪停下、有中獎時才播
    FX_AGAIN = "再拉一次"
    FX_AGAIN_METHOD = "spin"
    BIG_WIN = 10                                   # 贏到押注 10 倍以上:整頁「大獎！」

    def fx_title(self, result: str) -> str:
        w = self.last_win or 0
        return "大獎！" if w >= self.bet * self.BIG_WIN else f"+{w}"
    BG = "#3a2417"
    FELT = "wood"

    def __init__(self, root, *, records_path: str, coins_path: str, rng: Optional[random.Random] = None,
                 today: Callable[[], date] = date.today) -> None:
        super().__init__(root, title="拉霸", game_id="slots", records_path=records_path)
        self.rng = rng or random.Random()
        self.coins_path = coins_path
        self._today = today
        self.bet = slots.BETS[0]
        self.spinning = 0
        self.last_win: Optional[int] = None
        self._beside = [("星星", "櫻桃")] * 3             # 停下來時上下露出的圖
        self.state, self._can_save = self._load()
        self.machine = slots.Machine(self.state["coins"], rng=self.rng)
        self._refill()
        self.button("規則", lambda: self.show_text("拉霸規則", slots.RULES))
        self.win.bind("<space>", lambda _e: self.spin())
        self.render()
        self.say("押注後按「拉！」（空白鍵）。代幣沒有任何價值，只是好玩。")

    def progress(self) -> None:
        """沒有下到一半的局；代幣每轉一次就存。"""

    # ── 代幣存檔 ──
    def _load(self) -> tuple:
        from ..atomic_io import safe_load_json_ex
        data, status = safe_load_json_ex(self.coins_path, None)
        if status == "error":
            logging.warning("[拉霸] 代幣檔暫時讀不到，本次不存")
            return {"coins": slots.START_COINS, "refilled": ""}, False
        data = data if isinstance(data, dict) else {}
        try:
            coins = max(0, int(data.get("coins", slots.START_COINS)))
        except (TypeError, ValueError):
            coins = slots.START_COINS
        return {"coins": coins, "refilled": str(data.get("refilled") or ""),
                "spins": int(data.get("spins", 0) or 0), "best": int(data.get("best", 0) or 0)}, True

    def _save(self) -> None:
        self.state["coins"] = self.machine.coins
        if not self._can_save:
            return
        try:
            from ..atomic_io import atomic_write_json
            atomic_write_json(self.coins_path, self.state)
        except Exception:  # noqa: BLE001
            logging.warning("[拉霸] 存代幣失敗", exc_info=True)

    def _refill(self) -> None:
        """代幣不夠押最小注:每天補一次到 500 枚。"""
        today = self._today().isoformat()
        if self.machine.coins < min(slots.BETS) and self.state.get("refilled") != today:
            self.machine.coins = slots.REFILL
            self.state["refilled"] = today
            self._save()

    # ── 操作 ──
    def set_bet(self, b: int) -> None:
        if not self.spinning:
            self.bet = b
            self.render()

    def spin(self) -> None:
        if self.spinning:
            return
        self._refill()
        if self.machine.coins < self.bet:
            self.say("代幣不夠這個押注；換小一點的押注，或明天再來（會補 500 枚）。")
            return
        win = self.machine.spin(self.bet)
        if win is None:
            return
        self.fx.dismiss()                          # 新的一轉:上一轉的演出(含還沒出現的)收掉(外審第 1 輪)
        self.last_win = win
        self._beside = [(self.rng.choice(slots.SYMBOLS), self.rng.choice(slots.SYMBOLS)) for _ in range(3)]
        self.state["spins"] = self.state.get("spins", 0) + 1
        self.state["best"] = max(self.state.get("best", 0), win)
        self._save()
        self.recorded = False
        self.record("win" if win > 0 else "loss")         # 每轉一次記一筆:有中獎算贏
        self.spinning = SPIN_FRAMES
        self._animate()

    def _animate(self) -> None:
        if self.spinning <= 0:
            return
        self.spinning -= 1
        self.render()
        if self.spinning:
            self.later(FRAME_MS, self._animate)
        else:
            w = self.last_win or 0
            feats = game_feats.settle(self, "win" if w else "loss")
            self.say("　".join([f"中了 {w} 枚！" if w else "沒中，再試一次？", *feats]))
            if w > 0:                              # 中獎才演出;小獎在畫面上爆一下、不擋下一轉
                self.end_fx("win", compact=w < self.bet * self.BIG_WIN, badges=feats)
                if w >= self.bet * self.BIG_WIN:
                    fun_events.emit("slots", result="win", counted=True)

    # ── 畫面 ──
    def _symbol(self, name: str, x: float, y: float, size: float) -> None:
        d = cardart.px(self, size)
        image = game_art.symbol(name, d)
        photo = cardart._photos(self).get(image) if image is not None else None
        if photo is not None:
            self.cv.create_image(x, y, image=photo)
        else:
            self.cv.create_text(x, y, text=name, fill=SYMBOL_COLOR[name], font=(FONT, self.fs(26), "bold"))

    def _reel(self, k: int, x: float, y: float) -> None:
        """一個轉輪：中間那格是結果，上下露出半格。左邊的先停。"""
        w, h = REEL
        wpx, hpx = cardart.px(self, w), cardart.px(self, h)
        image = game_art.reel(wpx, hpx)
        photo = cardart._photos(self).get(image) if image is not None else None
        if photo is not None:
            self.cv.create_image(x, y, image=photo, anchor="nw")
        else:
            self.cv.create_rectangle(x, y, x + w, y + h, fill="#fffdf6", outline="")
        turning = self.spinning > (2 - k) * STOP_GAP
        slide = self.rng.uniform(-.5, .5) * ROW if turning else 0
        for row in (-1, 0, 1):
            steady = self.machine.reels[k] if row == 0 else self._beside[k][row > 0]
            self._symbol(self.rng.choice(slots.SYMBOLS) if turning else steady, x + w / 2, y + h / 2 + row * ROW + slide, 92)

    def render_scene(self) -> None:
        cv, m = self.cv, self.machine
        cx, cy, cw, ch = 40, 24, 560, 590
        windows = [(44 + k * 162, 116) for k in range(3)]
        for k, (x, y) in enumerate(windows):
            self._reel(k, cx + x, cy + y)
        wpx = cardart.px(self, cw)
        holes = tuple((cardart.px(self, x), cardart.px(self, y), cardart.px(self, x + REEL[0]), cardart.px(self, y + REEL[1])) for x, y in windows)
        if not cardart.draw_image(self, cx, cy, game_art.cabinet(wpx, cardart.px(self, ch), holes), wpx):
            cv.create_rectangle(cx, cy, cx + cw, cy + ch, outline="#e2b659", width=6)
        cv.create_text(cx + cw / 2, cy + 58, text="小蟎拉霸", fill="#ffe3a3", font=(FONT, self.fs(26), "bold"))
        mid = cy + 116 + REEL[1] / 2
        for x, tip in ((cx + 22, 12), (cx + cw - 22, -12)):                      # 中間那一排才算
            cv.create_polygon(x, mid - 10, x, mid + 10, x + tip, mid, fill="#ffd76a", outline="")
        cv.create_text(cx + cw / 2, cy + 374, text=f"代幣 {m.coins - (self.last_win or 0 if self.spinning else 0)}", fill="#fff6df", font=(FONT, self.fs(19), "bold"))
        for k, b in enumerate(slots.BETS):
            x, y, on = cx + 44 + k * 98, cy + 420, b == self.bet
            game_art.draw_panel(self, x, y, 88, 54, *(("#ffe08a", "#f0b93a", "#8a5a12") if on else ("#8c3a36", "#74292a", "#c99a4a")))
            cv.create_text(x + 44, y + 27, text=f"押 {b}", fill="#4a2a0a" if on else "#ffe9c4", font=(FONT, self.fs(13), "bold"))
            self.hit(x, y, x + 88, y + 54, lambda b=b: self.set_bet(b))
        x, y = cx + 352, cy + 410
        ready = not self.spinning
        game_art.draw_panel(self, x, y, 164, 74, *(("#ffcf5a", "#e09a1f", "#7a4b0c") if ready else ("#b59a68", "#97804f", "#6b5a35")))
        cv.create_text(x + 82, y + 37, text="拉！", fill="#4a2a0a", font=(FONT, self.fs(22), "bold"))
        self.hit(x, y, x + 164, y + 74, self.spin)
        cv.create_text(cx + cw / 2, cy + 536, text="轉動中…" if self.spinning else
                       f"轉過 {self.state.get('spins', 0)} 次，單次最多中 {self.state.get('best', 0)} 枚", fill="#f1cfa8",
                       font=(FONT, self.fs(12)))
        self._pay_table()

    def _pay_table(self) -> None:
        cv, x, y = self.cv, 636, 24
        game_art.draw_panel(self, x, y, 288, 590)
        cv.create_text(x + 24, y + 32, text="中間一排", anchor="w", fill="#3e2f22", font=(FONT, self.fs(15), "bold"))
        cv.create_text(x + 264, y + 32, text=f"押 {self.bet} 可得", anchor="e", fill="#8a7a63", font=(FONT, self.fs(12)))
        reels = [] if self.spinning else self.machine.reels
        pays = [((name,) * 3, times) for name, times in slots.TRIPLE.items()] + [(("櫻桃",) * 2, 3)]
        for k, (names, times) in enumerate(pays):
            top = y + 56 + k * 73
            hit = tuple(reels) == names or (len(names) == 2 and self.last_win and reels.count("櫻桃") == 2)
            if hit and self.last_win:
                cv.create_rectangle(x + 10, top + 2, x + 278, top + 71, fill="#ffe7a6", outline="#d9a441")
            elif k:
                cv.create_line(x + 20, top, x + 268, top, fill="#dccdaa")
            for j, name in enumerate(names):
                self._symbol(name, x + 48 + j * 52, top + 36, 44)
            cv.create_text(x + 264, top + 36, text=str(self.bet * times), anchor="e", fill="#3e2f22", font=(FONT, self.fs(16), "bold"))
