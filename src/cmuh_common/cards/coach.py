"""第一次玩的人看的小紙條（2026-12-27）：輪到你時，桌上寫一兩句「現在要做什麼、怎樣算贏」。大老二那一組、麻將、橋牌、骰子撲克共用。

這個遊戲還沒有戰績的人才看得到。同一張紙條看過兩次（你照著做了兩步）就不再出現；打完一局有了戰績，下次打開也不會再有。
不另外記「看過了」，所以沒有存檔要顧。字在 `LINES`，一張最多兩行。
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from .. import game_art, game_records

FONT = "Microsoft JhengHei UI"
TIMES = 2                                       # 同一張紙條出現幾次
_PAPER, _INK = ("#fffaf0", "#f4e8cf", "#cbb58c"), "#4a372c"

LINES: dict[str, dict[str, str]] = {
    "bigtwo": {
        "first": "最先出完 13 張牌的人贏。3 最小，2 最大。\n點一下選牌（可以選好幾張），再按「出牌」。",
        "beat": "要跟桌上出一樣多張，而且更大。\n點數一樣就比花色：♣ < ♦ < ♥ < ♠。不想出就按「過」。",
        "free": "別人都過了，換你隨便出：單張、對子，或五張。\n五張由小到大：順子、葫蘆（3＋2）、鐵支（4＋1）、同花順。",
        "raise": "「加碼」讓這一局的輸贏加倍，一場只能按一次。\n覺得這手牌會贏再按，不按也沒關係。",
    },
    "pickred": {
        "pair": "兩張加起來 10 就能撿走，像 4 和 6；10、J、Q、K 要一樣的。\n發亮的牌撿得到。只有紅色牌算分，紅 A 最多，20 分。",
        "none": "沒有能撿的：出一張放到桌上。紅色牌才算分，先放黑色的。",
    },
    "sevens": {
        "play": "每種花色從 7 往兩邊接，一次一張。發亮的都能出。",
        "cover": "沒得接就要蓋一張。蓋的點數最少的人贏，先蓋小的。",
    },
    "mahjong": {
        "throw": "湊成 5 組加 1 對就胡。一組是三張一樣，或同花色連號三張。\n每次摸一張、打一張：點一張湊不起來的牌。",
        "claim": "吃、碰是拿別人打的牌湊成一組，湊好就攤在桌上，不能再改。\n用不到就按「過」。",
    },
    "bridge": {
        "bid": "你和老穩一隊。叫牌是說要贏幾墩、哪個花色當王牌：\n1♥ 是 7 墩，2♥ 是 8 墩，NT 是沒有王牌。牌不好就 Pass。",
        "play": "四個人各出一張是一墩，最大的那張贏。\n要跟第一張同花色；沒有的話可以用王牌吃，或隨便墊一張。",
    },
    "dicepoker": {
        "first": "一回合擲三次：想留的骰子點一下，其他的再擲。\n然後在右邊選一格填分，換小算。\n13 格都填完，總分高的人贏。",
    },
}


class Coach:
    """`win` 是遊戲視窗。畫面重畫時 `draw`，你做完一步就 `did`。"""

    def __init__(self, win: Any) -> None:
        self._win = win
        self.on = False
        self._seen: Counter[str] = Counter()
        self.now = ""                           # 桌上現在是哪一張
        self.start()

    def start(self) -> None:
        """新的一局：有戰績了就不用教。"""
        self.on = not game_records.played(self._win.records_path, self._win.game_id)

    def wants(self, key: str) -> bool:
        """這張紙條還要不要出現。"""
        return self.on and self._seen[key] < TIMES

    def did(self) -> None:
        """你照著做了一步。"""
        if self.now:
            self._seen[self.now] += 1
            self.now = ""

    def clear(self) -> None:
        """重畫之前。"""
        self.now = ""

    def draw(self, key: str, x: float, y: float) -> bool:
        """畫一張，上緣中間在 (x, y)；不用畫時回 False。"""
        if not self.wants(key):
            return False
        win, cv = self._win, self._win.cv
        words = cv.create_text(x, y, text=LINES[win.game_id][key], justify="center", fill=_INK, font=(FONT, win.fs(10.5)))
        x1, y1, x2, y2 = cv.bbox(words)                     # 還沒放大：量到的是字的實際大小
        w, h = (x2 - x1) / win.s + 32, (y2 - y1) / win.s + 14
        game_art.draw_panel(win, x - w / 2, y, w, h, *_PAPER)
        cv.coords(words, x, y + h / 2)
        cv.tag_raise(words)
        self.now = key
        return True
