"""摸起來、拎起來、放下來的手感：身體的彈性、被拎著的搖晃、游標是不是在來回地摸。純計算，不碰 Tk。"""
from __future__ import annotations

_STEP = 1 / 60
SOFT, HARD = 420.0, 980.0                                   # 落地多快算「輕輕放下」、多快算「摔下來」（px/s）


class Spring:
    """身體的高度：1.0 是平常；碰一下會壓扁，再彈回來，停了就不再算。"""

    _K, _C = 250.0, 13.0

    def __init__(self) -> None:
        self._off = self._v = 0.0

    def kick(self, power: float) -> None:
        """正的是往上拉長，負的是壓扁。0.15 大約是矮一成半。"""
        self._v = max(-6.0, min(6.0, self._v + power * 26))

    @property
    def moving(self) -> bool:
        return self._off != 0 or self._v != 0

    def step(self, dt: float) -> None:
        while dt > 0 and self.moving:
            h = min(dt, _STEP)
            dt -= h
            self._v += (-self._K * self._off - self._C * self._v) * h
            self._off += self._v * h
            if abs(self._off) < .012 and abs(self._v) < .2:
                self._off = self._v = 0.0

    @property
    def tall(self) -> float:
        """畫的時候用的高度；分成幾格，畫過的圖才能重複用。"""
        return max(.76, min(1.2, 1 + round(self._off / .04) * .04))


class Swing:
    """被拎著的時候身體往哪邊甩：-1 往左、1 往右，手停了會晃幾下才停。"""

    _K, _C = 90.0, 5.0

    def __init__(self) -> None:
        self.at = self._v = 0.0

    def step(self, dt: float, speed: float) -> None:
        """`speed` 是手現在往右多快（px/s）；身體會落在後面。"""
        pull = max(-1.0, min(1.0, -speed / 700))
        while dt > 0:
            h = min(dt, _STEP)
            dt -= h
            self._v += (self._K * (pull - self.at) - self._C * self._v) * h
            self.at = max(-1.2, min(1.2, self.at + self._v * h))


class Stroke:
    """游標在身上來回摸：換過兩次方向才算，只是經過不算。"""

    _TURN, _FAR, _WITHIN, _GONE = 7.0, 45.0, 1.6, 1.1

    def __init__(self) -> None:
        self._at: float | None = None
        self._edge = 0.0
        self._way = 0
        self._turns: list[float] = []
        self._far = 0.0
        self.last = -99.0
        self.on = False

    def move(self, t: float, x: float) -> bool:
        """游標到了 x。正在摸就是 True。"""
        if self._at is None or t - self.last > self._GONE:
            self._at, self._edge, self._way, self._turns, self._far, self.on = x, x, 0, [], 0.0, False
        self._far += abs(x - self._at)
        self._at, self.last = x, t
        way = 1 if x > self._edge else -1
        if self._way == 0 and abs(x - self._edge) >= self._TURN:
            self._way = way
        if (x - self._edge) * self._way > 0:
            self._edge = x
        elif abs(x - self._edge) >= self._TURN:
            self._way, self._edge = -self._way, x
            self._turns = [s for s in self._turns if t - s <= self._WITHIN] + [t]
            self.on = self.on or len(self._turns) >= 2 and self._far >= self._FAR
        return self.on

    def still(self, t: float) -> bool:
        """手離開了。"""
        return t - self.last > self._GONE

    def stop(self) -> None:
        self._at, self.on = None, False


def look_toward(dx: float, dy: float, half: float, tall: float, facing: int) -> str:
    """眼睛往哪裡看（`sprites.GAZE`）。`dx`、`dy` 是從腳底中間算，往右、往下是正的。"""
    ahead = dx * facing
    up = -dy > tall * 1.15
    if ahead < -half * .7:
        return "back"
    if ahead > half * .7:
        return "upfront" if up else "front"
    return "up" if up else ""
