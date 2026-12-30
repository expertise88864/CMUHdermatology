"""小蟎的另外幾個姿勢：捲起來睡、站起來、拿著東西、趴著；還有塞在被窩裡的枕頭（使用者 2026-12-27）。
坐著、伸懶腰、翻肚子、被拎起來這些在 `poses_play`。

`sprites.render` 依 `Look.pose` 來這裡畫。花色、帽子、衣服和原來的樣子用同一套字元與顏色。純函式。
"""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from . import birthmarks, catalog, faces, limbs, sprites, traits, traits_new

if TYPE_CHECKING:
    from .sprites import Look, _Grid

CURL, STAND, HOLD, LOAF, PILLOW = "curl", "stand", "hold", "loaf", "pillow"
_GROUND = sprites.YB + 3                                    # 身體最下面一列（下面還有一列輪廓）


def _ball(g: _Grid, cx: float, cy: float, rx: float, ry: float, part: int, shade: float = .45) -> None:
    for y in range(g.h):
        for x in range(g.w):
            dx, dy = (x + .5 - cx) / rx, (y + .5 - cy) / ry
            if dx * dx + dy * dy <= 1:
                g.set(x, y, "s" if dy > shade else "b", part)


def _over(g: _Grid, top: _Grid) -> None:
    """`top` 先描邊，再疊到 `g` 上面。"""
    sprites._outline(top)
    for i, c in enumerate(top.a):
        if c:
            g.a[i], g.part[i] = c, top.part[i]


def _marks(g: _Grid, look: Look, rows: tuple[int, ...] = (), columns: tuple[int, int] | None = None, where: str = birthmarks.WHOLE) -> None:
    """身體的環紋、品種的花紋和天生的記號。尾巴另外畫的時候，`where` 說這一塊是哪裡。"""
    pattern = catalog.VARIETY_BY_ID.get(look.variety, catalog.VARIETIES[0]).pattern
    for y in range(g.h):
        for x in range(g.w):
            c, part = g.get(x, y), g.pt(x, y)
            if c != "b" or not part:
                continue
            if part == 2 and (y in rows or columns and x % 3 == 0 and y < columns[1] and x > columns[0]):
                g.set(x, y, "ROYGUV"[(x // 3 + y // 3) % 6] if pattern == "rainbow" else "r")
            elif pattern == "dots" and (x * 5 + y * 7) % 11 == 0 or pattern == "stars" and (x * 3 + y * 5) % 13 == 0:
                g.set(x, y, "x")
            elif part == 2 and (pattern == "seeds" and (x * 7 + y * 3) % 9 == 0 or pattern == "goldDots" and (x * 5 + y * 3) % 10 == 0):
                g.set(x, y, "x")
            elif pattern == "cow" and any((x - cx) ** 2 + (y - cy) ** 2 <= r for cx, cy, r in ((16, 17, 6), (25, 23, 3) if part == 2 else (30, 18, 4), (16, 8, 4), (25, 5, 3))):
                g.set(x, y, "x")
    birthmarks.body(g, look.mark, look.variety, where)


def _shine(g: _Grid, x: int, y: int) -> None:
    for dx, dy in ((0, 0), (1, 0), (0, 1)):
        g.set(x + dx, y + dy, "h")


def _face(g: _Grid, look: Look, x: int, y: int, gap: int = 5) -> None:
    mood = look.mood
    turn, lift = sprites.GAZE.get(look.gaze, (0, 0)) if mood in faces.GAZING else (0, 0)
    birthmarks.face(g, look.mark, look.variety, x, x + gap, y, 3, y + 3)
    for eye in (x + turn, x + gap + turn):
        if faces.eye(g, mood, eye, y + lift, 3, eye > x + turn):
            pass
        elif mood in ("sleep", "yawn"):
            for i in range(3):
                g.set(eye + i, y + 1, "e")
        elif mood == "happy":
            g.set(eye, y + 1, "e")
            g.set(eye + 1, y, "e")
            g.set(eye + 2, y + 1, "e")
        else:
            for j in range(3):
                g.set(eye, y + lift + j, "e")
                g.set(eye + 1, y + lift + j, "e")
            if mood != "wow":
                g.set(eye, y + lift, "w")
                g.set(eye + 1, y + lift + 2, "w")
    for cheek in (x - 1, x, x + gap + 2, x + gap + 3):
        if g.pt(cheek, y + 3) == 1:
            g.set(cheek, y + 3, "p")
    mouth = x + (gap + 1) // 2
    if mood in ("chomp", "wow"):
        g.set(mouth, y + 3, "m")
        g.set(mouth + 1, y + 3, "m")
        g.set(mouth, y + 4, "t")
        g.set(mouth + 1, y + 4, "m")
    elif mood == "yawn":
        for dx, dy, c in ((0, 2, "m"), (1, 2, "m"), (-1, 3, "m"), (0, 3, "t"), (1, 3, "t"), (2, 3, "m"), (-1, 4, "m"), (0, 4, "t"), (1, 4, "t"), (2, 4, "m"), (0, 5, "m"), (1, 5, "m")):
            g.set(mouth + dx, y + dy, c)
    elif mood == "sad":
        g.set(mouth, y + 3, "m")
        g.set(mouth + 1, y + 3, "m")
        g.set(mouth - 1, y + 4, "m")
        g.set(mouth + 2, y + 4, "m")
    elif not faces.mouth(g, mood, mouth, y + 3):
        g.set(mouth, y + 3, "m")
        g.set(mouth + 1, y + 3, "m")
        if mood == "happy":
            g.set(mouth, y + 4, "t")
            g.set(mouth + 1, y + 4, "t")
    if look.acc == "mask":
        for yy in range(y + 3, y + 7):
            for xx in range(x - 2, x + gap + 4):
                if g.pt(xx, yy) == 1 and g.get(xx, yy) != "o":
                    g.set(xx, yy, "N" if yy == y + 4 else "M")


def _worn(g: _Grid, look: Look, eyes: tuple[int, int], top: tuple[int, int], neck: tuple[int, int], gap: int = 5) -> None:
    """頭上的耳朵、葉子、帽子，還有眼鏡、圍巾、領結。`top` 是頭頂，`neck` 是脖子中間。"""
    v = catalog.VARIETY_BY_ID.get(look.variety, catalog.VARIETIES[0])
    x, y = eyes
    if look.acc in ("glasses", "shades"):
        for ex in (x, x + gap):
            for yy in range(y - 1, y + 4):
                for xx in range(ex - 1, ex + 3):
                    if look.acc == "shades" or yy in (y - 1, y + 3) or xx in (ex - 1, ex + 2):
                        g.set(xx, yy, "k")
        for xx in range(x + 3, x + gap - 1):
            g.set(xx, y, "k")
    elif look.acc == "bowtie":
        sprites._stamp(g, ("R.R", "RDR", "R.R"), *neck)
    elif look.acc == "scarf":
        for xx in range(neck[0] - 5, neck[0] + 6):
            for yy in (neck[1] - 1, neck[1]):
                if g.pt(xx, yy):
                    g.set(xx, yy, "R" if (xx + yy) % 3 else "D")
        for yy in range(neck[1] + 1, neck[1] + 5):
            g.set(neck[0] - 4, yy, "R")
            g.set(neck[0] - 3, yy, "D")
    if v.nose:
        g.set(x + 3, y + 2, "O")
        g.set(x + 4, y + 2, "O")
    hat = catalog.ITEM_BY_ID.get(look.hat) if look.hat else None
    if hat is not None and hat.rows:
        sprites._stamp(g, traits_new.squeezed(hat.rows, top[1] + 2), top[0], top[1] + 1)
    elif v.ears:
        sprites._stamp(g, limbs.ears(catalog.ITEM_BY_ID["bunny"].rows, "bunny", look.ears), top[0], max(top[1] + 1, 6))
    elif traits.has_head(v.id) and traits.grown(look.stage):
        own = sprites._Grid(g.w, g.h)
        traits.head(own, v.id, *top, look.ears)
        sprites._outline(own)
        for i, c in enumerate(own.a):                        # 長在頭上：碰到頭的那一邊不描邊
            if c and (c != "o" or not g.a[i]):
                g.a[i] = c
    elif v.leaf:
        for dx, dy, c in ((0, -1, "G"), (1, -1, "g"), (-1, -2, "G"), (2, -2, "G"), (0, -2, "g")):
            g.set(top[0] + dx, top[1] + dy, c)


def _dressed(g: _Grid, look: Look, first: int, last: int) -> None:
    """衣服：`first`–`last` 列的身體換成衣服的顏色。"""
    cloth = catalog.ITEM_BY_ID.get(look.cloth) if look.cloth else None
    if cloth is None or cloth.slot != "cloth":
        return
    for y in range(first, last + 1):
        xs = [x for x in range(g.w) if g.pt(x, y) == 2]
        for x in xs:
            stripe = cloth.deco in ("stripe", "sailor") and y == last - 1 or cloth.deco == "dots" and (x * 3 + y * 5) % 7 == 0 or cloth.deco == "sailor" and y <= first + 1 or cloth.deco == "band" and y == (first + last) // 2 and x % 2
            g.set(x, y, "3" if stripe else "2" if x > xs[-1] - 2 or y == last else "1")
        if xs and cloth.deco in ("coat", "buttons") and (cloth.deco == "coat" or (y - first) % 2):
            g.set((xs[0] + xs[-1]) // 2 + 1, y, "3")
    if cloth.deco == "pocket":
        for x in (17, 18, 19):
            g.set(x, last - 3, "3")


_SIZE = {1: .62, 2: .74, 3: .87}                            # 小時候比較小隻


class _Body:
    """把成蟲的位置換算成這一隻的大小：腳底不動，往中間縮。"""

    def __init__(self, look: Look) -> None:
        self.f = _SIZE.get(look.stage, 1.0)
        self.short = catalog.VARIETY_BY_ID.get(look.variety, catalog.VARIETIES[0]).short
        self.variety = look.variety if traits.grown(look.stage) else ""
        self.floats = self.variety in traits.FLOATS and not look.feet

    def x(self, x: float) -> float:
        return 20 + (x - 20) * self.f

    def y(self, y: float) -> float:
        return _GROUND + 1 - (_GROUND + 1 - y) * self.f

    def ball(self, g: _Grid, cx: float, cy: float, rx: float, ry: float, part: int, shade: float = .45, plain: bool = False) -> None:
        _ball(g, self.x(cx), self.y(cy), rx * self.f, ry * self.f, part, shade)
        if not plain:
            traits.ball(g, self.variety, self.x(cx), self.y(cy), rx * self.f, ry * self.f, part)

    def at(self, x: float, y: float) -> tuple[int, int]:
        return sprites._r(self.x(x)), sprites._r(self.y(y))


def curl(g: _Grid, look: Look) -> None:
    """捲成一團睡，尾巴繞到前面。`frame` 1 是吸氣：背高一格。"""
    up, body = look.frame & 1, _Body(look)
    body.ball(g, 21 if body.short else 19.5, 21.5 - up * .5, 8.4 if body.short else 10, 7.6 + up * .5, 2)
    _marks(g, look, columns=(8, body.at(0, 19)[1]), where=birthmarks.TRUNK)
    _dressed(g, look, body.at(0, 14)[1] - up, body.at(0, 22)[1])
    sprites._outline(g)
    tail = sprites._Grid(g.w, g.h)
    body.ball(tail, 17 if body.short else 15, 25.5, 5.4 if body.short else 7, 3.6, 2)
    if not body.short:
        body.ball(tail, 9, 24.2, 3, 2.4, 2)
    traits.tail(tail, body.variety, *body.at(9, 23))
    _marks(tail, look, where=birthmarks.TAIL)
    _over(g, tail)
    _covered(g, look.cover)
    head = sprites._Grid(g.w, g.h)
    body.ball(head, 26, 22.5, 6.6, 6.4, 1, .5)
    _marks(head, look)
    _over(g, head)
    _shine(g, *body.at(23, 18))
    gap = 4 if body.f > .8 else 3
    eyes = sprites._r(body.x(26) - (gap + 3) / 2 - .5), body.at(0, 21)[1]
    if look.mood == "sleep" and look.acc in ("glasses", "shades"):   # 睡覺會先把眼鏡拿下來
        look = replace(look, acc="")
    _face(g, look, *eyes, gap)
    _worn(g, look, eyes, body.at(26, 16), body.at(21, 27), gap)


def _covered(g: _Grid, how: str) -> None:
    """冬天蓋到背上的小被子，夏天墊在下面的涼蓆；畫在頭以前，臉都露在外面。"""
    if how == "mat":
        from . import seasons
        for x, y, c in seasons.mat():
            if g.get(x, y) is None:
                g.set(x, y, c)
    elif how == "quilt":
        inside = [(x, y) for y in range(g.h) for x in range(g.w) if g.get(x, y) not in (None, "o")]
        left, top = min(x for x, _y in inside), min(y for _x, y in inside)
        for x, y in inside:
            if x > left + 2 and y > top:
                hem = x <= left + 4 or y <= top + 1         # 白白的滾邊
                g.set(x, y, "*" if hem or (x % 5 == 2 and y % 4 == 1) else "=" if y > _GROUND - 2 else "+")


def stand(g: _Grid, look: Look) -> None:
    """站起來，前腳空著，或舉著帶回來的東西。`frame` 1 是輕輕踮一下。"""
    up, body = look.frame & 1, _Body(look)
    body.ball(g, 20, 23, 6.4, 6.4, 2, .6)
    body.ball(g, 14 if body.short else 12, 27, 4 if body.short else 6, 2.3, 2, .2)
    traits.tail(g, body.variety, *body.at(8, 26), look.tail, 2)
    _marks(g, look, rows=tuple(body.at(0, y)[1] for y in (19, 22, 25)))
    for i, part in enumerate(g.part):                        # 尾巴露在衣服外面
        if part == 2 and i % g.w < body.at(13.6, 0)[0]:
            g.part[i] = traits.EXTRA
    _dressed(g, look, body.at(0, 18)[1], body.at(0, 26)[1])
    shoes = catalog.ITEM_BY_ID.get(look.feet) if look.feet else None
    foot = "f" if shoes is None else "7" if "7" in shoes.colors else "5"
    if body.floats:
        traits.hem(g, body.at(15, 0)[0], body.at(26, 0)[0], _GROUND)
    for x in () if body.floats else (body.at(16.5, 0)[0], body.at(23, 0)[0]):
        g.set(x, _GROUND, foot, 3)
        g.set(x + 1, _GROUND, foot, 3)
    sprites._outline(g)
    head = sprites._Grid(g.w, g.h)
    body.ball(head, 21, 11.5, 7, 6.8, 1, .55)
    if up:
        head.a, head.part = head.a[g.w:] + [None] * g.w, head.part[g.w:] + [0] * g.w
    _marks(head, look)
    _over(g, head)
    x, y = body.at(17, 7)
    _shine(g, x, y - up)
    gap = 5 if body.f > .8 else 4 if body.f > .7 else 3
    eyes = sprites._r(body.x(21) - (gap + 2) / 2 + .4), body.at(0, 10)[1] - up
    _face(g, look, *eyes, gap)
    arm, top = body.at(26, 19)
    arms = sprites._Grid(g.w, g.h)
    for y in (top, top + 2):
        for x in range(arm, arm + 3):
            arms.set(x, y, "l", 3)
        arms.set(arm + 3, y, "f", 3)
    sprites._outline(arms)
    for i, c in enumerate(arms.a):                           # 手臂接在身體上，那一邊不描邊
        if c and not (c == "o" and i % g.w < arm):
            g.a[i] = c
    neck = body.at(21, 18)
    _worn(g, look, eyes, (body.at(21, 0)[0], body.at(0, 5)[1] - up), neck, gap)


def pillow(g: _Grid, look: Look) -> None:
    """被子掀開：裡面是枕頭。`frame` 1 是塞反了，露出一隻枕頭耳朵。"""
    for y in range(17, _GROUND + 1):
        for x in range(9, 31):
            if (x in (9, 30) or y in (17, _GROUND)) and (x in (9, 10, 29, 30) and y in (17, 18, _GROUND - 1, _GROUND)):
                continue
            g.set(x, y, "8" if y > _GROUND - 3 else "7", 2)
    for x in range(12, 28, 5):
        for y in range(19, _GROUND - 2, 4):
            g.set(x, y, "9")
    for x in (13, 14, 15, 22, 23, 24):                       # 用筆畫的睡臉
        g.set(x, 22, "k")
    for x in (18, 19):
        g.set(x, 24, "k")
    sprites._outline(g)
    if look.frame & 1:
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1), (0, 2)):
            g.set(29 + dx, 14 + dy, "7")
        for dx, dy in ((-1, 0), (2, 0), (0, -1), (1, -1), (2, 1), (-1, 1), (-1, 2), (1, 2)):
            g.set(29 + dx, 14 + dy, "o")


def hand(look: Look) -> tuple[int, int]:
    """站著時手的前端在哪一格：拿著的東西貼在這裡。"""
    x, y = _Body(look).at(26, 19)
    return x + 3, y + 3


PILLOW_COLOURS = {"7": "#f4efe4", "8": "#ddd3c2", "9": "#e9c9cf", "o": "#6b5647"}
DRAW = {CURL: curl, STAND: stand, HOLD: stand, PILLOW: pillow}

from . import poses_play, poses_turn  # noqa: E402 — 那邊要用上面這些畫法

DRAW.update(poses_play.DRAW)
DRAW[poses_turn.TURN] = poses_turn.turn

from . import poses_game  # noqa: E402 — 也要用 `poses_play` 的坐姿

DRAW.update(poses_game.DRAW)
