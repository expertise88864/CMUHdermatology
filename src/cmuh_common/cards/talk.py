"""牌友說的話（使用者 2026-12-27）：短短一句，畫成名牌旁邊的小紙條，兩秒多就收掉。大老二和麻將共用。

不吵人：說過一句之後要隔幾手才會再說（加碼、收手、剩一張這種要緊的例外），同一句不會連著說兩次。
阿急藏不住話：麻將快胡時常常會說出來，聽得懂的人就佔便宜；老穩和小算不會。
"""
from __future__ import annotations

import random
import time
from collections.abc import Mapping
from typing import Any

from .. import game_art

FONT = "Microsoft JhengHei UI"
SHOW_MS, QUIET = 2600, 12                   # 一句留多久；說完之後隔幾手才能再說閒話
_PAPER = "#fffaf0", "#f4e8cf", "#cbb58c"
_INK = "#4a372c"

LINES: dict[str, dict[str, tuple[str, ...]]] = {
    "阿急": {
        "raise": ("這局我要了，加碼！", "手氣來了，加碼！"),
        "fold": ("這把不行，先收。", "算了，等下一局。"),
        "big": ("先走囉。", "這張給你看看。", "別擋我。"),
        "last": ("剩一張，看好了。", "就差一張！"),
        "win": ("早說了，要快。", "哈，先走了。"),
        "lost": ("啊，慢了一步。", "差一點點！"),
        "beaten": ("你還有這張？", "哎，被壓了。"),
        "block": ("你別想走。", "等等，還沒完。"),
        "behind": ("最後一局，我要追了。",),
        "ahead": ("最後一局，照樣搶快。",),
        "claim": ("這張我要！", "來得好。", "剛好缺這張。"),
        "ready": ("快了快了。", "就等一張了。", "哎呀，快坐不住了。"),
        "few": ("牌快沒了，快點快點。",),
        "draw": ("唉，白忙一場。",),
    },
    "老穩": {
        "raise": ("想了很久，加碼。", "這手牌，可以。"),
        "fold": ("這手牌不值得。", "先讓一步。"),
        "big": ("留到現在，剛好。", "不急，現在才出。"),
        "last": ("只剩一張了。", "慢慢來，剩一張。"),
        "win": ("不急，也會到。", "穩穩地贏。"),
        "lost": ("打得好。", "這局讓你。"),
        "beaten": ("嗯，你也留著。", "好牌。"),
        "block": ("這張不能放你過。", "先擋一下。"),
        "behind": ("還有一局，不急。",),
        "ahead": ("最後一局，守住就好。",),
        "claim": ("這組可以開。", "好，就這樣。"),
        "guard": ("有人快胡了，小心點。", "先打安全的。"),
        "few": ("剩不多了，別急。",),
        "draw": ("沒放槍就好。",),
    },
    "小算": {
        "raise": ("算過了，加碼。", "勝算夠，加碼。"),
        "fold": ("收手比較划算。", "算算還是收。"),
        "big": ("留到現在才出。", "跟我想的一樣。"),
        "last": ("還有一張，你猜。", "剩一張。你記得是哪張嗎？"),
        "win": ("跟我算的一樣。", "剛剛好。"),
        "lost": ("這步我沒算到。", "你留得漂亮。"),
        "beaten": ("原來在你手上。", "這張我漏算了。"),
        "block": ("算到你剩這張。", "不能讓你走。"),
        "behind": ("最後一局加倍，追得回來。",),
        "ahead": ("最後一局加倍，還不能放鬆。",),
        "claim": ("這張有用。", "這樣快一步。"),
        "few": ("剩不到十張了。",),
        "draw": ("可惜，下一局再來。",),
    },
}


class Talk:
    """`win` 是遊戲視窗；重畫的最後呼叫 `draw`。"""

    def __init__(self, win: Any) -> None:
        self._win, self._job = win, ""
        self.rng = random.Random()                      # 不用遊戲的亂數：說不說話不影響發牌
        self._now: tuple[int, str] | None = None        # 誰、說什麼
        self._until = 0.0
        self._quiet = 0
        self._last: dict[tuple[str, str], str] = {}
        win.cv.bind("<Destroy>", lambda _event: self._cancel(), add="+")

    @property
    def said(self) -> dict[int, str]:
        """現在桌上看得到的那句話。"""
        return {self._now[0]: self._now[1]} if self._now else {}

    def clear(self) -> None:
        """新的一局。"""
        self._cancel()
        self._now, self._quiet = None, 0

    def passed(self) -> None:
        """有人出了一手。"""
        self._quiet = max(0, self._quiet - 1)

    def say(self, p: int, name: str, what: str, chance: float = 1.0) -> bool:
        """`p` 說一句；`chance` 小於 1 的是閒話，剛說過就先不說。"""
        lines = LINES.get(name, {}).get(what, ())
        if not lines or chance < 1 and (self._quiet or self.rng.random() >= chance):
            return False
        fresh = [one for one in lines if one != self._last.get((name, what))] or list(lines)
        text = self._last[name, what] = self.rng.choice(fresh)
        self._now, self._until, self._quiet = (p, text), time.monotonic() + SHOW_MS / 1000, QUIET
        return True

    # ── 畫 ──
    def draw(self, spots: Mapping[int, tuple[float, float, bool, bool]], *, stay: bool = False) -> None:
        """`spots`：每個座位的紙條靠哪裡（x, y, 靠右嗎, 名牌在旁邊嗎；不然名牌在上面）。`stay`：一局結束，不收掉。"""
        self._cancel()
        left = round((self._until - time.monotonic()) * 1000)
        if self._now is None or left <= 0 and not stay:
            self._now = None
            return
        p, text = self._now
        win, (x, y, right, beside) = self._win, spots[p]
        cv, before = win.cv, set(win.cv.find_all())
        words = cv.create_text(0, 0, text=text, anchor="w", fill=_INK, font=(FONT, win.fs(10.5)))
        x1, _y1, x2, _y2 = cv.bbox(words)                                    # 還沒放大：量到的是字的實際大小
        w, h = (x2 - x1) / win.s + 24, 30.0
        x = x - w if right else x
        game_art.draw_panel(win, x, y, w, h, *_PAPER)
        way = 1 if right else -1                                             # 小尖角朝著說話的人
        if beside:
            tip = x + w - 1 if right else x + 1
            cv.create_polygon(tip, y + 9, tip, y + 21, tip + 9 * way, y + 13, fill=_PAPER[0], outline="")
        else:
            tip = x + w - 20 if right else x + 20
            cv.create_polygon(tip - 7, y + 2, tip + 7, y + 2, tip + 5 * way, y - 8, fill=_PAPER[0], outline="")
        cv.coords(words, x + 12, y + h / 2)
        cv.tag_raise(words)
        for item in set(cv.find_all()) - before:
            cv.addtag_withtag("talk", item)
        if not stay:
            self._job = cv.after(left, self._hide)

    def _hide(self) -> None:
        self._job, self._now = "", None
        self._win.cv.delete("talk")

    def _cancel(self) -> None:
        if self._job:
            self._win.cv.after_cancel(self._job)
            self._job = ""
