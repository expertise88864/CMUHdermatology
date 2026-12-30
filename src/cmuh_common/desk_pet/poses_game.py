"""小蟎陪你玩遊戲時的姿勢：抓著繩子往後拉、兩隻前腳舉高、伸長脖子聞（使用者 2026-12-28）。

和 `poses` 同一套畫法與顏色。`frame` 是同一個姿勢的下一格。純函式。
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from . import poses, poses_play, sprites, traits

if TYPE_CHECKING:
    from .sprites import Look, _Grid

PULL, UP, SNIFF = "pull", "up", "sniff"
_GROUND = sprites.YB + 3
_GRIP = {0: (30, 20), 1: (32, 19)}                          # 拉繩子時手在哪一格（還沒換算大小）


def _limb(g: _Grid, x0: int, y0: int, x1: int, y1: int, foot: str = "f") -> None:
    """一隻伸出去的腳：兩格粗，前端是腳掌，疊在最上面。"""
    limb = sprites._Grid(g.w, g.h)
    far = max(abs(x1 - x0), abs(y1 - y0), 1)
    for n in range(far + 1):
        x, y = x0 + (x1 - x0) * n / far, y0 + (y1 - y0) * n / far
        for dy in (0, 1):
            limb.set(x, y + dy, foot if n > far - 2 else "l", 3)
    poses._over(g, limb)


def pull(g: _Grid, look: Look) -> None:
    """整隻往後仰，腳頂著地面拉。`frame` 1 是換氣：身體直起來，被繩子帶過去一點。"""
    ease, body = look.frame & 1, poses._Body(look)
    hx, hy = (16.5, 11.6) if ease else (11, 13.4)
    tail = sprites._Grid(g.w, g.h)
    body.ball(tail, 8.5 if not body.short else 11, 26.8, 4.6, 2.3, 2, .2)
    traits.tail(tail, body.variety, *body.at(8, 26))
    poses._marks(tail, look, where=poses.birthmarks.TAIL)
    poses._over(g, tail)
    foot = poses_play._foot(look)
    if not body.floats:
        _limb(g, *body.at(18, 25), *body.at(26, 28), foot)          # 前面那隻腳伸直了頂著
    trunk = sprites._Grid(g.w, g.h)
    for k in (3, 2, 1, 0):                                   # 從屁股往後上方斜上去
        t = k / 3
        body.ball(trunk, 17 + (hx + 2 - 17) * t, 24 + (18.5 - 24) * t, 6 - .7 * t, 5.2 - .6 * t, 2, .55, plain=k > 0)
    poses._marks(trunk, look, rows=tuple(body.at(0, y)[1] for y in (20, 23, 26)), where=poses.birthmarks.TRUNK)
    poses._dressed(trunk, look, body.at(0, 19)[1], body.at(0, 27)[1])
    if body.floats:
        traits.hem(trunk, body.at(12, 0)[0], body.at(23, 0)[0], _GROUND)
    poses._over(g, trunk)
    if not body.floats:
        x = body.at(14.5, 0)[0]
        for dx in range(3):
            g.set(x + dx, _GROUND, foot, 3)
            g.set(x + dx, _GROUND + 1, "o")
    head = sprites._Grid(g.w, g.h)
    body.ball(head, hx, hy, 6.9, 6.6, 1, .55)
    poses._marks(head, look)
    poses._over(g, head)
    poses._shine(g, *body.at(hx - 3.5, hy - 4.5))
    gap = 5 if body.f > .8 else 4 if body.f > .7 else 3
    eyes = sprites._r(body.x(hx + 1) - (gap + 2) / 2 + .4), body.at(0, hy - 1.2)[1]
    poses._face(g, look, *eyes, gap)
    poses._worn(g, look, eyes, body.at(hx, hy - 6.5), body.at(hx + 3, 18.8), gap)
    gx, gy = _GRIP[ease]
    _limb(g, *body.at(hx + 6, 20), *body.at(gx, gy))
    _limb(g, *body.at(hx + 6, 22), *body.at(gx - 4, gy + 1.6))


def grip(look: Look) -> tuple[int, int]:
    """拉繩子時手的前端在哪一格：繩子接在這裡。"""
    x, y = poses._Body(look).at(*_GRIP[look.frame & 1])
    return x, y + 1


def up(g: _Grid, look: Look) -> None:
    """坐著，兩隻前腳舉高：扶著頭上的東西，或是歡呼。`frame` 1 是手再高一點。"""
    eyes, gap = poses_play._seated(g, look)
    poses_play._finish(g, look, eyes, gap)
    body, high = poses._Body(look), look.frame & 1
    for side in (-1, 1):
        x0, y0 = body.at(20.6 + side * 6.4, 18)
        x1, y1 = body.at(20.6 + side * 9.6, 9.5 - 2 * high)
        limb = sprites._Grid(g.w, g.h)
        for y in range(y1, y0 + 1):
            t = (y - y1) / max(1, y0 - y1)
            x = sprites._r(x1 + (x0 - x1) * t * t)
            for dx in (0, 1):
                limb.set(x + dx, y, "f" if y < y1 + 2 else "l", 3)
        poses._over(g, limb)


def sniff(g: _Grid, look: Look) -> None:
    """四隻腳站著，脖子伸得長長的往前聞。`frame` 1 是鼻子再往前一格。"""
    more, body = look.frame & 1, poses._Body(look)
    tail = sprites._Grid(g.w, g.h)
    body.ball(tail, 8.5 if not body.short else 11, 24.4, 4.6, 2.6, 2, .3)
    traits.tail(tail, body.variety, *body.at(7, 24))
    poses._marks(tail, look, where=poses.birthmarks.TAIL)
    poses._over(g, tail)
    trunk = sprites._Grid(g.w, g.h)
    body.ball(trunk, 14.5, 22.6, 6.2, 5.2, 2, .5)
    for k in range(1, 5):                                    # 往前上方伸出去的脖子
        t = k / 4
        body.ball(trunk, 14.5 + (24 + more - 14.5) * t, 22.6 - 3 * t, 5.6 - 1.2 * t, 4.8 - .8 * t, 2, .5, plain=True)
    poses._marks(trunk, look, columns=(body.at(9, 0)[0], body.at(0, 23)[1]), where=poses.birthmarks.TRUNK)
    poses._dressed(trunk, look, body.at(0, 18)[1], body.at(0, 26)[1])
    foot = poses_play._foot(look)
    if body.floats:
        traits.hem(trunk, body.at(9, 0)[0], body.at(21, 0)[0], _GROUND)
    for at in () if body.floats else (10, 14, 18, 21):
        x, top = body.at(at, 25)
        for y in range(top, _GROUND):
            trunk.set(x, y, "l", 3)
            trunk.set(x + 1, y, "l", 3)
        trunk.set(x, _GROUND, foot, 3)
        trunk.set(x + 1, _GROUND, foot, 3)
    poses._over(g, trunk)
    head = sprites._Grid(g.w, g.h)
    body.ball(head, 28 + more, 17.4, 6.6, 6.2, 1, .55)
    poses._marks(head, look)
    poses._over(g, head)
    poses._shine(g, *body.at(25 + more, 13))
    gap = 5 if body.f > .8 else 4 if body.f > .7 else 3
    eyes = sprites._r(body.x(29 + more) - (gap + 2) / 2 + .4), body.at(0, 16)[1]
    poses._face(g, look, *eyes, gap)
    poses._worn(g, look, eyes, body.at(28 + more, 11.4), body.at(24, 23), gap)


DRAW = {PULL: pull, UP: up, SNIFF: sniff}
