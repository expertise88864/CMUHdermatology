"""轉身的那一格：臉朝著你，身體藏在後面（使用者 2026-12-28）。左右兩張圖直接換過去會像閃一下，中間夾這一格。純函式。"""
from __future__ import annotations

from typing import TYPE_CHECKING

from . import catalog, poses, sprites, traits

if TYPE_CHECKING:
    from .sprites import Look, _Grid

TURN = "turn"


def turn(g: _Grid, look: Look) -> None:
    """`frame` 1 是走到一半轉身：另外兩隻腳著地。"""
    body, stage = poses._Body(look), catalog.STAGES[look.stage]
    r = stage.R + (.5 if body.short else 0)
    top = sprites.YB - 1 - 2 * r                            # 和側面差不多高，轉過去不會長高
    back = sprites._Grid(g.w, g.h)
    traits.tail(back, body.variety, 23, round(top + 5), look.tail)         # 從兩隻耳朵中間露出來
    low = sprites.YB + 1 - r * .62                          # 身體藏在頭後面，只在下面露出一圈肚子
    poses._ball(back, 20, low, r + .4, r * .62, 2)
    traits.ball(back, body.variety, 20, low, r + .4, r * .62, 2)
    poses._marks(back, look, columns=(0, round(top + r)))
    poses._dressed(back, look, round(top + 2), sprites.YB - 1)
    foot = _foot(look)
    if body.floats:
        traits.hem(back, round(20 - r), round(20 + r), poses._GROUND)
    for n, x in enumerate((20 - r, 20 - r * .45, 20 + r * .45 - 1, 20 + r - 1)) if not body.floats else ():
        lift = look.walk and (n + look.frame) % 2
        for dx in (0, 1):
            back.set(x + dx, sprites.YB, "l", 3)
            back.set(x + dx, sprites.YB + 1, foot if lift else "l", 3)
            if not lift:
                back.set(x + dx, sprites.YB + 2, foot, 3)
    poses._over(g, back)
    head = sprites._Grid(g.w, g.h)
    poses._ball(head, 20, top + r, r, r, 1, .5)
    traits.ball(head, body.variety, 20, top + r, r, r, 1)
    poses._marks(head, look)
    poses._over(g, head)
    poses._shine(g, round(20 - r * .55), round(top + r * .4))
    gap = 5 if body.f > .8 else 4 if body.f > .7 else 3
    eyes = sprites._r(20 - (gap + 2) / 2), sprites._r(top + r * .72)
    poses._face(g, look, *eyes, gap)
    poses._worn(g, look, eyes, (20, sprites._r(top)), (20, sprites.YB), gap)


def _foot(look: Look) -> str:
    from . import poses_play
    return poses_play._foot(look)
