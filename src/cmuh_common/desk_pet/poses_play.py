"""小蟎陪你的時候的姿勢：坐著、伸懶腰、洗臉、捂臉、翻肚子、被拎起來、滾成一顆球。

和 `poses` 同一套畫法與顏色。`frame` 是同一個姿勢的下一格。純函式。
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from . import catalog, limbs, poses, sprites, traits

if TYPE_CHECKING:
    from .sprites import Look, _Grid

SIT, WASH, SHY, STRETCH, BELLY, DANGLE, LIMP, ROLL = "sit", "wash", "shy", "stretch", "belly", "dangle", "limp", "roll"
SWINGS = 5                                                  # 被拎著搖晃有幾格：0 往後甩、2 垂直、4 往前甩
_GROUND = sprites.YB + 3


def _foot(look: Look) -> str:
    shoes = catalog.ITEM_BY_ID.get(look.feet) if look.feet else None
    return "f" if shoes is None else "7" if "7" in shoes.colors else "5"


def _paw(g: _Grid, x: int, y: int) -> None:
    """一隻前腳：小小的圓頭，疊在最上面。"""
    paw = sprites._Grid(g.w, g.h)
    for dx in range(3):
        paw.set(x + dx, y, "l", 3)
        paw.set(x + dx, y + 1, "f", 3)
    poses._over(g, paw)


def _seated(g: _Grid, look: Look, lean: int = 0, down: int = 0) -> tuple[tuple[int, int], int]:
    """坐著的身體和頭。回左眼的位置和兩眼的距離。"""
    body = poses._Body(look)
    tail = sprites._Grid(g.w, g.h)
    body.ball(tail, 13 if body.short else 10.5, 27, 4 if body.short else 6.2, 2.5, 2, .2)
    traits.tail(tail, body.variety, *body.at(7, 26), look.tail)
    if body.variety not in traits.TAIL:
        limbs.wag(tail, look.tail)
    poses._marks(tail, look, where=poses.birthmarks.TAIL)
    poses._over(g, tail)
    trunk = sprites._Grid(g.w, g.h)
    body.ball(trunk, 18.5, 23.6, 6.8, 6.2, 2, .55)
    poses._marks(trunk, look, rows=tuple(body.at(0, y)[1] for y in (20, 23, 26)), where=poses.birthmarks.TRUNK)
    poses._dressed(trunk, look, body.at(0, 19)[1], body.at(0, 27)[1])
    if body.floats:
        traits.hem(trunk, body.at(13, 0)[0], body.at(25, 0)[0], _GROUND)
    poses._over(g, trunk)
    foot = _foot(look)
    for x in () if body.floats else (body.at(15.5, 0)[0], body.at(21.5, 0)[0]):
        for dx in range(3):
            g.set(x + dx, _GROUND, foot, 3)
            g.set(x + dx, _GROUND + 1, "o")
    head = sprites._Grid(g.w, g.h)
    body.ball(head, 21 + lean, 14.4 + down, 7, 6.7, 1, .55)
    poses._marks(head, look)
    poses._over(g, head)
    x, y = body.at(17 + lean, 10 + down)
    poses._shine(g, x, y)
    gap = 5 if body.f > .8 else 4 if body.f > .7 else 3
    return (sprites._r(body.x(21 + lean) - (gap + 2) / 2 + .4), body.at(0, 13 + down)[1]), gap


def _finish(g: _Grid, look: Look, eyes: tuple[int, int], gap: int, lean: int = 0, down: int = 0) -> None:
    body = poses._Body(look)
    poses._face(g, look, *eyes, gap)
    poses._worn(g, look, eyes, (body.at(21 + lean, 0)[0], body.at(0, 7.9 + down)[1]), body.at(20 + lean, 20.5 + down), gap)


def _above_ground(g: _Grid) -> None:
    """圍巾垂到地面下的剪掉。"""
    for i in range((_GROUND + 2) * g.w, g.w * g.h):
        g.a[i] = None


def sit(g: _Grid, look: Look) -> None:
    """坐好。`frame` 1 是歪著頭。"""
    lean = look.frame & 1
    eyes, gap = _seated(g, look, lean, lean)
    _finish(g, look, eyes, gap, lean, lean)
    x, y = poses._Body(look).at(21, 25)
    _paw(g, x, y)


def wash(g: _Grid, look: Look) -> None:
    """坐著洗臉：前腳在臉頰邊上下。"""
    eyes, gap = _seated(g, look)
    _finish(g, look, eyes, gap)
    _paw(g, eyes[0] + gap + 1, eyes[1] + 3 - 2 * (look.frame & 1))


def shy(g: _Grid, look: Look) -> None:
    """害羞：臉紅紅的，兩隻前腳捂著嘴。`frame` 1 低頭看旁邊。"""
    low = look.frame & 1
    eyes, gap = _seated(g, look, -low, low)
    _finish(g, look, eyes, gap, -low, low)
    x, y = eyes
    for cheek in (x - 2, x - 1, x, x + gap + 1, x + gap + 2, x + gap + 3):
        for row in (y + 3, y + 4):
            if g.pt(cheek, row) == 1 and g.get(cheek, row) in ("b", "s", "p", "x"):
                g.set(cheek, row, "p")
    middle = x + (gap + 1) // 2
    _paw(g, middle - 3, y + 4)
    _paw(g, middle + 1, y + 4)


def stretch(g: _Grid, look: Look) -> None:
    """伸懶腰：前面壓低，屁股翹高。`frame` 1 再拉長一點。"""
    more, body = look.frame & 1, poses._Body(look)
    back = 13 if body.short else 11 - more
    tail = sprites._Grid(g.w, g.h)
    if traits.has_tail(body.variety):
        traits.tail(tail, body.variety, *body.at(back - 2, 17 - more), look.tail)
    else:
        body.ball(tail, back - 4, 14.5 - more, 2.4, 4, 2)
    poses._over(g, tail)
    trunk = sprites._Grid(g.w, g.h)
    body.ball(trunk, back, 20.5 - more, 5.8, 5.6, 2, .5)
    for k in range(1, 6):                                    # 背往前往下斜
        t = k / 5
        body.ball(trunk, back + (25 - back) * t, 20.5 - more + (24.5 - 20.5 + more) * t, 5.6 - .9 * t, 5.2 - 1.1 * t, 2, .5, plain=True)
    poses._marks(trunk, look, columns=(body.at(back - 4, 0)[0], body.at(0, 24)[1]))
    poses._dressed(trunk, look, body.at(0, 19)[1], body.at(0, 25)[1])
    foot = _foot(look)
    for at in () if body.floats else (back - 2, back + 2):
        x, top = body.at(at, 24)
        for y in range(top, _GROUND):
            trunk.set(x, y, "l", 3)
            trunk.set(x + 1, y, "l", 3)
        trunk.set(x, _GROUND, foot, 3)
        trunk.set(x + 1, _GROUND, foot, 3)
    poses._over(g, trunk)
    head = sprites._Grid(g.w, g.h)
    body.ball(head, 28 + more, 23.4, 6.4, 6, 1, .55)
    poses._marks(head, look)
    poses._over(g, head)
    poses._shine(g, *body.at(25 + more, 19))
    gap = 4 if body.f > .8 else 3
    eyes = sprites._r(body.x(28 + more) - (gap + 2) / 2 + .4), body.at(0, 22)[1]
    poses._face(g, look, *eyes, gap)
    poses._worn(g, look, eyes, body.at(28 + more, 17.6), body.at(23, 27), gap)
    _above_ground(g)
    x, y = body.at(29 + more, 28)
    _paw(g, x, y)


def belly(g: _Grid, look: Look) -> None:
    """翻過來露出肚子，四隻小腳在空中。`frame` 換邊踢。"""
    kick, body = look.frame & 1, poses._Body(look)
    trunk = sprites._Grid(g.w, g.h)
    long = 7.2 if body.short else 10.5
    tail = sprites._Grid(g.w, g.h)
    traits.tail(tail, body.variety, *body.at(18 - long, 25))
    poses._over(g, tail)
    body.ball(trunk, 16.5, 25, long, 4.5, 2, .55)
    poses._marks(trunk, look, columns=(body.at(16.5 - long, 0)[0], body.at(0, 24)[1]))
    poses._dressed(trunk, look, body.at(0, 21)[1], body.at(0, 29)[1])
    left, top = body.at(16.5 - long * .55, 21.6)
    right = body.at(16.5 + long * .5, 0)[0]
    if not look.cloth:
        for x in range(left, right + 1):                     # 肚子的顏色淡一點
            for y in (top + 1, top + 2):
                if trunk.pt(x, y) == 2:
                    trunk.set(x, y, "h")
    legs = max(2, catalog.STAGES[look.stage].legs)
    foot = _foot(look)
    for k in range(0 if body.floats else legs):
        x = sprites._r(left + (right - left) * k / (legs - 1))
        up = 1 if (k + kick) % 2 else 0
        for y in range(top - 1 - up, top + 1):
            trunk.set(x, y, "l", 3)
            trunk.set(x + 1, y, "l", 3)
        trunk.set(x, top - 2 - up, foot, 3)
        trunk.set(x + 1, top - 2 - up, foot, 3)
    poses._over(g, trunk)
    head = sprites._Grid(g.w, g.h)
    body.ball(head, 28, 23.6, 6.6, 6.3, 1, .6)
    poses._marks(head, look)
    poses._over(g, head)
    poses._shine(g, *body.at(25, 19))
    gap = 4 if body.f > .8 else 3
    eyes = sprites._r(body.x(28) - (gap + 2) / 2 + .4), body.at(0, 22)[1]
    poses._face(g, look, *eyes, gap)
    poses._worn(g, look, eyes, body.at(28, 17.2), body.at(22, 28), gap)
    _above_ground(g)


def _held(g: _Grid, look: Look, limp: bool) -> None:
    """被拎著：頭在上面，身體垂下來跟著搖。`limp` 是放鬆的，手腳都掛著。"""
    lean, body = min(SWINGS - 1, max(0, look.frame)) - 2, poses._Body(look)
    low = 28 if limp else 27.4
    tail = sprites._Grid(g.w, g.h)
    if not body.short:
        body.ball(tail, 20 + lean * 2.6, low, 3.4, 2.6 if limp else 3.2, 2)
    traits.tail(tail, body.variety, *body.at(16 + lean * 2, 28), limbs.LOW if limp else max(0, lean))      # 尾巴跟著甩
    poses._marks(tail, look, where=poses.birthmarks.TAIL)
    poses._over(g, tail)
    trunk = sprites._Grid(g.w, g.h)
    body.ball(trunk, 20 + lean * 1.3, 22, 5.2, 6 if limp else 5.4, 2, .5)
    poses._marks(trunk, look, rows=tuple(body.at(0, y)[1] for y in (20, 23, 26)), where=poses.birthmarks.TRUNK)
    poses._dressed(trunk, look, body.at(0, 18)[1], body.at(0, 25)[1])
    foot = "l" if body.floats else _foot(look)
    for row, y in enumerate((20,) if body.floats else (20, 24)):        # 飄著的只有手，沒有腳
        for side in (-1, 1):
            x, at = body.at(20 + lean * (.9 + row * .7) + side * 6, y)
            if limp:                                         # 手腳往下掛
                for d in range(2):
                    trunk.set(x, at + d, "l", 3)
                trunk.set(x, at + 2, foot, 3)
            else:                                            # 緊張：伸得直直的
                trunk.set(x, at, "l", 3)
                trunk.set(x + side, at, foot, 3)
    poses._over(g, trunk)
    head = sprites._Grid(g.w, g.h)
    body.ball(head, 20.5, 11.8, 6.9, 6.5, 1, .55)
    poses._marks(head, look)
    poses._over(g, head)
    poses._shine(g, *body.at(17, 7))
    gap = 5 if body.f > .8 else 4 if body.f > .7 else 3
    eyes = sprites._r(body.x(20.5) - (gap + 2) / 2 + .4), body.at(0, 10.6)[1]
    poses._face(g, look, *eyes, gap)
    poses._worn(g, look, eyes, body.at(20.5, 5.3), body.at(20.5, 17.6), gap)


def roll(g: _Grid, look: Look) -> None:
    """縮成一顆球滾：`frame` 每格轉四分之一圈。"""
    body, turn = poses._Body(look), (look.frame % 4) * math.pi / 2
    cx, cy, r = 20.0, 21.6, 7.9
    body.ball(g, cx, cy, r, r, 2, .6, plain=body.variety not in ("cloud", "grape"))       # 耳朵、葉子都收進去
    ax, ay = body.x(cx), body.y(cy)
    for y in range(g.h):
        for x in range(g.w):
            if g.pt(x, y) != 2:
                continue
            dx, dy = x + .5 - ax, y + .5 - ay
            u, v = dx * math.cos(turn) + dy * math.sin(turn), dy * math.cos(turn) - dx * math.sin(turn)
            if u < 0 and int(math.hypot(u + 2, v)) % 3 == 0:                     # 背上的環紋跟著轉
                g.set(x, y, "r")
    poses._marks(g, look, where=poses.birthmarks.TAIL)
    sprites._outline(g)

    def spot(u: float, v: float) -> tuple[int, int]:
        u, v = u * body.f, v * body.f
        return math.floor(ax + u * math.cos(turn) - v * math.sin(turn)), math.floor(ay + u * math.sin(turn) + v * math.cos(turn))
    for u, v in ((2, -2.4), (2, -1.4), (5.6, -2.4), (5.6, -1.4)):
        g.set(*spot(u, v), "e")
    for u, v in ((3.4, .9), (4.4, .9)):
        g.set(*spot(u, v), "m")
    g.set(*spot(.6, .4), "p")


def nape(look: Look) -> tuple[int, int]:
    """被拎著的時候，手抓在哪一格。"""
    return poses._Body(look).at(17, 7)


DRAW = {SIT: sit, WASH: wash, SHY: shy, STRETCH: stretch, BELLY: belly, ROLL: roll,
        DANGLE: lambda g, look: _held(g, look, False), LIMP: lambda g, look: _held(g, look, True)}
