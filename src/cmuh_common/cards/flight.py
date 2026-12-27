"""牌在桌上怎麼動（使用者 2026-12-27）：拿起、出牌、理牌、發牌。大老二那一組牌桌、麻將、橋牌共用。

每次重畫時，遊戲用 `put` 說「這張牌現在在哪裡」；`land` 拿上一次的位置來比，位置變了的牌就從原來的地方過去。
所以你出的牌是從手上那個位置飛出去，剩下的牌自己靠攏；動到一半又重畫，也會從半路接著走。
飛到桌上的牌走一條弧線，影子留在桌上。全部看時鐘；點得到的位置從頭到尾都是定位，不擋操作。
Windows 關掉動畫的電腦、還沒顯示的視窗，直接在定位。

計時、快慢和時間長短都用共用的 `game_motion`；這裡只管「哪張牌從哪裡到哪裡」。
"""
from __future__ import annotations

import math
from typing import Any, NamedTuple, Optional

from .. import cardart, game_art, game_motion
from ..game_motion import FLY_LEAST_MS, FLY_MS, STAGGER_MOST_MS, STAGGER_MS

_NEAR = 1.5                                     # 差這麼一點就不用動


class Spot(NamedTuple):
    tag: str
    x: float                        # 牌的中心
    y: float
    w: float
    h: float
    start: Optional[tuple[float, float]]                    # 第一次出現時從哪裡來；None 就直接在定位
    flies: bool
    wait: float                     # 晚幾毫秒出發


class Move(NamedTuple):
    """一張正在過去的牌。"""
    key: Any
    spot: Spot
    dx: float                       # 從定位的哪一邊過來（畫布像素）
    dy: float
    shade: Any


class Flight:
    def __init__(self, win: Any) -> None:
        self._win, self._motion = win, game_motion.of(win)
        self._scene: Any = None
        self._was: dict[Any, tuple[float, float]] = {}      # 上一次（或現在飛到）哪裡
        self._now: dict[Any, Spot] = {}
        self.moves: list[Move] = []                         # 這一次重畫有哪些牌換了位置
        self.dealt = False                                  # 這一次重畫是新的一局：手牌要發進來

    @property
    def moving(self) -> bool:
        return self._motion.busy

    def begin(self, scene: Any) -> None:
        """重畫開始。`scene` 是哪一局；換了就忘掉舊的位置。"""
        self._motion.stop()
        self.dealt = scene is not self._scene
        if self.dealt:
            self._scene, self._was = scene, {}
        self._now = {}

    def put(self, key: Any, tag: str, x: float, y: float, w: float, h: float, *, start: Optional[tuple[float, float]] = None,
            flies: bool = False, wait: float = 0) -> None:
        """`key` 這張牌（中心在 x、y）畫在這裡，畫布上的標籤是 `tag`。"""
        self._now[key] = Spot(tag, x, y, w, h, start, flies, wait)

    def land(self) -> None:
        """都畫好、也放大到定位之後：位置變了的牌從原來的地方過去。"""
        win, before = self._win, self._was
        self._was = {key: (spot.x, spot.y) for key, spot in self._now.items()}
        self.moves = []
        if self._motion.still():
            return
        moved = [(key, spot, old) for key, spot in self._now.items() if (old := before.get(key, spot.start)) is not None
                 and math.hypot(old[0] - spot.x, old[1] - spot.y) >= _NEAR]
        gap, flown = min(STAGGER_MS, STAGGER_MOST_MS / max(1, sum(spot.flies for _key, spot, _old in moved) - 1)), 0
        for key, spot, old in moved:
            if spot.flies:
                spot = spot._replace(wait=spot.wait + flown * gap)
                flown += 1
            self.moves.append(Move(key, spot, (old[0] - spot.x) * win.s, (old[1] - spot.y) * win.s, self._shadow(spot)))
        for move in self.moves:
            self._go(move)

    def _go(self, move: Move) -> None:
        cv, s, spot = self._win.cv, self._win.s, move.spot
        far = math.hypot(move.dx, move.dy) / s
        high = min(30.0, far * .14) * s if spot.flies else 0.0
        at = [0.0, 0.0, 0.0, 0.0]                           # 牌、影子現在離定位多遠

        def step(t: float) -> None:
            x, y, up = move.dx * (1 - t), move.dy * (1 - t), high * math.sin(math.pi * min(1.0, t))
            cv.move(spot.tag, x - at[0], y - up - at[1])
            if move.shade is not None:
                cv.move(move.shade, x + up * .25 - at[2], y + up * .35 - at[3])
                if t >= 1:
                    cv.delete(move.shade)
            at[:] = x, y - up, x + up * .25, y + up * .35
            self._was[move.key] = spot.x + x / s, spot.y + (y - up) / s
        step(0.0)                                           # 還沒輪到它出發：先停在原來的地方
        self._motion.run(min(FLY_MS, FLY_LEAST_MS + far * .7) if spot.flies else FLY_LEAST_MS, step, delay=spot.wait)

    def _shadow(self, spot: Spot) -> Any:
        """飛起來的牌下面那塊影子，先放在定位。"""
        win = self._win
        if not spot.flies or not win.cv.find_withtag(spot.tag):
            return None
        try:
            photo = cardart._photos(win).get(game_art.shade(cardart.px(win, spot.w), cardart.px(win, spot.h)))
        except ImportError:                                 # 沒有 Pillow：沒有影子，牌照樣會飛
            return None
        if photo is None:
            return None
        item = win.cv.create_image(win.ox + (spot.x + 3) * win.s, win.oy + (spot.y + 5) * win.s, image=photo)
        win.cv.tag_lower(item, spot.tag)
        return item
