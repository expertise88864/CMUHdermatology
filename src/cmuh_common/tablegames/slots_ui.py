# -*- coding: utf-8 -*-
"""拉霸視窗(使用者 2026-12-08)。只用虛擬代幣;代幣存在 settings/slots.json,不夠押時隔天補 500 枚。"""
from __future__ import annotations

import logging
import random
from datetime import date
from typing import Callable, Optional

from ..game_window import FONT, ScaledGameWindow
from . import slots

SYMBOL_COLOR = {"7": "#e53935", "小蟎": "#d9826a", "BAR": "#263238", "鈴鐺": "#f9a825", "星星": "#fbc02d",
                "櫻桃": "#c2185b"}
SPIN_FRAMES = 14
FRAME_MS = 60


class SlotsWindow(ScaledGameWindow):
    FX = False                                     # 每轉一次都記一筆:演出在轉輪停下、有中獎時才播
    FX_AGAIN = "再拉一次"
    FX_AGAIN_METHOD = "spin"
    BIG_WIN = 10                                   # 贏到押注 10 倍以上:整頁「大獎！」

    def fx_title(self, result: str) -> str:
        w = self.last_win or 0
        return "大獎！" if w >= self.bet * self.BIG_WIN else f"+{w}"
    BG = "#3b1f4a"

    def __init__(self, root, *, records_path: str, coins_path: str, rng: Optional[random.Random] = None,
                 today: Callable[[], date] = date.today) -> None:
        super().__init__(root, title="拉霸", game_id="slots", records_path=records_path)
        self.rng = rng or random.Random()
        self.coins_path = coins_path
        self._today = today
        self.bet = slots.BETS[0]
        self.spinning = 0
        self.last_win: Optional[int] = None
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
            self.say(f"中了 {w} 枚！" if w else "沒中，再試一次？")
            if w > 0:                              # 中獎才演出;小獎在畫面上爆一下、不擋下一轉
                self.end_fx("win", compact=w < self.bet * self.BIG_WIN)

    # ── 畫面 ──
    def render_scene(self) -> None:
        cv, W = self.cv, self.W
        m = self.machine
        cv.create_rectangle(170, 60, W - 170, 420, fill="#7b1fa2", outline="#ffd54f", width=6)
        cv.create_text(W / 2, 95, text="小 蟎 拉 霸", fill="#ffd54f", font=(FONT, self.fs(22), "bold"))
        for k in range(3):
            x = 230 + k * 175
            sym = m.reels[k] if not self.spinning else self.rng.choice(slots.SYMBOLS)
            cv.create_rectangle(x, 140, x + 150, 330, fill="#fffdf6", outline="#4a148c", width=4)
            cv.create_text(x + 75, 235, text=sym, fill=SYMBOL_COLOR[sym],
                           font=(FONT, self.fs(34 if len(sym) <= 2 else 26), "bold"))
        cv.create_line(220, 235, W - 220, 235, fill="#ffd54f", width=2, dash=(6, 4))
        cv.create_text(W / 2, 380, text=f"代幣 {m.coins}　押注 {self.bet}", fill="#ffffff",
                       font=(FONT, self.fs(16), "bold"))
        for k, b in enumerate(slots.BETS):
            x = 230 + k * 120
            sel = b == self.bet
            cv.create_rectangle(x, 450, x + 100, 495, fill="#ffd54f" if sel else "#5e35b1", outline="#ffffff", width=2)
            cv.create_text(x + 50, 472, text=f"押 {b}", fill="#3b1f4a" if sel else "#ffffff",
                           font=(FONT, self.fs(12), "bold"))
            self.hit(x, 450, x + 100, 495, lambda b=b: self.set_bet(b))
        bx = 600
        cv.create_oval(bx, 440, bx + 130, 510, fill="#e53935", outline="#ffffff", width=3)
        cv.create_text(bx + 65, 475, text="拉！", fill="#ffffff", font=(FONT, self.fs(18), "bold"))
        self.hit(bx, 440, bx + 130, 510, self.spin)
        pay = "　".join(f"{s}×3 ={v}倍" for s, v in slots.TRIPLE.items()) + "　兩個櫻桃 ×3"
        cv.create_text(W / 2, 560, text=pay, fill="#e1bee7", font=(FONT, self.fs(10)), width=(W - 80) * self.s)
        cv.create_text(W / 2, 600, text=f"轉過 {self.state.get('spins', 0)} 次，單次最多中 {self.state.get('best', 0)} 枚",
                       fill="#ce93d8", font=(FONT, self.fs(10)))
