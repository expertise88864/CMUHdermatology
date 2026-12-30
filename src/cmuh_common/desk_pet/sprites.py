# -*- coding: utf-8 -*-
"""小蟎像素圖產生器。純函式：輸入階段/品種/表情/服裝 → 40×32 的顏色格子（None = 透明）。

與 2026-12-04 使用者確認的瀏覽器預覽 v2 同一套演算法（JS Math.round 以 _r 對齊）,
所以正式版長得跟預覽一樣。Tk 端（window.py）再把格子放大成 PhotoImage。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from . import birthmarks, catalog, faces, limbs, traits

GW, GH = 40, 32
YB = GH - 6                    # 身體最下面一列;腳在 YB+1、腳掌 YB+2、輪廓 YB+3
BASELINE_ROW = YB + 4          # 「地面」在第幾列的上緣（腳掌輪廓的下緣）

BASE_PAL = {
    "e": "#2b1d17", "w": "#ffffff", "p": "#ff9aa8", "m": "#a8404a", "t": "#ff7a8a", "k": "#2a2430",
    "Z": "#bfe3ff", "R": "#e2473f", "D": "#a52d2a", "W": "#ffffff", "Y": "#f6c445", "y": "#fff3b8",
    "Q": "#c9661d", "O": "#f58e2a", "G": "#5cae5a", "g": "#3c7a3b", "T": "#d9b77a", "P": "#f9adc0",
    "K": "#e8577e", "B": "#c88a4a", "n": "#8a5426", "c": "#9a5b35", "C": "#5c3322", "U": "#4f86d9",
    "V": "#8a5cd6", "M": "#bfe4f2", "N": "#8cc4dc", "X": "#3a3a3a",
    "J": "#55b894", "j": "#2f8a6c", "q": "#ff9d3f", "d": "#e6d6cf",
    "S": "#5f9ab5", "s": "#7ab3cc",                         # 水裡的影子、深一點的水
}
ITEM_OUTLINE = "#4a2f24"


def _r(v: float) -> int:
    """與 JS Math.round 相同的四捨五入（.5 一律往上）,Python round 是銀行家捨入。"""
    return int(math.floor(v + 0.5))


class _Grid:
    __slots__ = ("w", "h", "a", "part")

    def __init__(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.a: list[Optional[str]] = [None] * (w * h)
        self.part = [0] * (w * h)          # 1 頭 2 身體 3 腳 4 身上另外長的（`traits_art.EXTRA`）

    def set(self, x: float, y: float, c: str, part: Optional[int] = None) -> None:
        xi, yi = _r(x), _r(y)
        if 0 <= xi < self.w and 0 <= yi < self.h:
            self.a[yi * self.w + xi] = c
            if part is not None:
                self.part[yi * self.w + xi] = part

    def get(self, x: int, y: int) -> Optional[str]:
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.a[y * self.w + x]
        return None

    def pt(self, x: int, y: int) -> int:
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.part[y * self.w + x]
        return 0


def _stamp(g: _Grid, rows, ax: float, ay: float) -> None:
    w = max(len(r) for r in rows)
    x0 = _r(ax) - w // 2
    y0 = _r(ay) - len(rows) + 1
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c != ".":
                g.set(x0 + i, y0 + j, c)


def _outline(g: _Grid) -> None:
    w, a, end = g.w, g.a, g.w * g.h
    add = set()
    for at, c in enumerate(a):                              # 從有顏色的格子往外找，比每一格都看四邊快三倍
        if c:
            x = at % w
            if x and not a[at - 1]:
                add.add(at - 1)
            if x < w - 1 and not a[at + 1]:
                add.add(at + 1)
            if at >= w and not a[at - w]:
                add.add(at - w)
            if at + w < end and not a[at + w]:
                add.add(at + w)
    for at in add:
        a[at] = "o"


@dataclass(frozen=True)
class Look:
    """一張圖要長什麼樣子（也是快取鍵）。"""
    stage: int
    variety: str = "cream"
    mood: str = "normal"       # normal / happy / sleep / sad / wow / chomp / yawn，其他的在 `faces`
    frame: int = 0
    walk: bool = False
    sy: float = 1.0            # 垂直縮放（肚子餓變扁、跳舞伸縮）
    hat: str = ""
    cloth: str = ""
    feet: str = ""
    acc: str = ""
    crack: bool = False        # 蛋快孵化的裂痕
    pose: str = ""             # 另外的姿勢，見 `poses`；空的是平常四隻腳站著
    gaze: str = ""             # 眼睛看哪裡：front / back / up / upfront；空的是看前面
    back: str = ""             # 背上的、拿著的，見 `backs`
    tail: int = 0              # 尾巴、耳朵擺在哪裡，見 `limbs`
    ears: int = 0
    cover: str = ""            # 捲著睡時蓋的：quilt / mat，見 `seasons`
    mark: str = ""             # 天生的記號，見 `birthmarks`；蛋和照片以外的示範圖沒有


@dataclass
class Sprite:
    w: int
    h: int
    px: list                   # 長度 w*h 的 '#rrggbb' 或 None

    def at(self, x: int, y: int) -> Optional[str]:
        return self.px[y * self.w + x]

    def mirrored(self) -> "Sprite":
        out = []
        for y in range(self.h):
            out.extend(reversed(self.px[y * self.w:(y + 1) * self.w]))
        return Sprite(self.w, self.h, out)


    def squashed(self, sy: float, ground: int) -> "Sprite":
        """壓扁或拉長：腳底（`ground` 列的上緣）不動。"""
        out: list = []
        for y in range(self.h):
            at = ground - 1 - _r((ground - 1 - y) / sy) if y < ground else y
            out.extend(self.px[at * self.w:(at + 1) * self.w] if 0 <= at < self.h else [None] * self.w)
        return Sprite(self.w, self.h, out)


GAZE = {"front": (1, 0), "back": (-1, 0), "up": (0, -1), "upfront": (1, -1)}


def palette_for(look: Look) -> dict:
    v = catalog.VARIETY_BY_ID.get(look.variety, catalog.VARIETIES[0])
    pal = dict(BASE_PAL)
    pal.update(v.pal)
    if look.mark and look.stage:
        birthmarks.paint(pal, look.mark, look.variety, look.mood in faces.SHUT)
    for item_id in (look.cloth, look.feet, look.back):
        item = catalog.ITEM_BY_ID.get(item_id) if item_id else None
        if item is not None:
            pal.update(item.colors)
    return pal


def _egg(g: _Grid, look: Look) -> None:
    cx, by, rx, ry = GW / 2, YB + 3, 5.6, 6.8
    cy = by - ry
    for y in range(GH):
        for x in range(GW):
            dx, dy = (x + .5 - cx) / rx, (y + .5 - cy) / ry
            if dx * dx + dy * dy <= 1:
                g.set(x, y, "s" if dx + dy > .85 else "b", 1)
    for y in range(GH):
        for x in range(GW):
            if (x + .5 - (cx - 2.2)) ** 2 + (y + .5 - (cy - 3)) ** 2 <= 2.2:
                g.set(x, y, "h")
    for dx, dy in () if traits.traits_art.shell(g, look.variety) else ((-3, 0), (2, -4), (3, 3), (-1, 4)):
        g.set(cx + dx, cy + dy, "r")
        g.set(cx + dx + 1, cy + dy, "r")
    ey = _r(cy) + 1
    for dx in (-3, -2, 1, 2):
        g.set(cx + dx, ey, "e")
    for dx in (-4, -3, 2, 3):
        g.set(cx + dx, ey + 1, "p")
    g.set(cx - 1, ey + 1, "m")
    g.set(cx, ey + 1, "m")
    if look.crack:
        for dx, dy in ((-2, -5), (-1, -4), (0, -5), (1, -4), (2, -5)):
            g.set(cx + dx, cy + dy, "o")
    _outline(g)
    hat = catalog.ITEM_BY_ID.get(look.hat) if look.hat else None
    if hat is not None and hat.rows:
        _stamp(g, hat.rows, cx, _r(cy - ry) + 1)


def _body(g: _Grid, look: Look) -> None:  # noqa: C901 — 一張圖的步驟就是這麼多，拆開反而難對照預覽
    st = catalog.STAGES[look.stage]
    v = catalog.VARIETY_BY_ID.get(look.variety, catalog.VARIETIES[0])
    R, Lt, n = st.R, st.Lt, st.legs
    lying = look.pose == "loaf"                      # 趴著：腳收在身體下面
    if v.short:
        Lt = max(3, _r(Lt * .5))
        R += .5
    sy = look.sy or 1.0
    Ry = R * sy
    total = Lt + 2 * R
    x0 = _r((GW - total) / 2) - 1
    hx = x0 + Lt + R
    hy = YB + 1 - Ry
    neck = _r(hx)
    # 身體：往尾巴漸細，尾巴微微翹起
    for x in range(x0, neck + 1):
        t = min(1.0, max(0.0, (x + .5 - x0) / (hx - x0)))
        r = (2.3 + (R * .84 - 2.3) * math.sin(math.pi / 2 * t)) * sy * (.6 if x == x0 else 1)
        yc = YB + 1 - r - (1 - t) * 1.4
        for y in range(GH):
            dy = y + .5 - yc
            if abs(dy) <= r:
                c = "b"
                if dy > r * .4:
                    c = "s"
                elif (neck - x) % 3 == 0 and x < hx - R * .6:
                    c = "r"
                g.set(x, y, c, 2)
    # 頭
    for y in range(GH):
        for x in range(GW):
            dx, dy = (x + .5 - hx) / R, (y + .5 - hy) / Ry
            if dx * dx + dy * dy <= 1:
                g.set(x, y, "s" if dy > .48 else "b", 1)
    # 頭上的亮面
    for y in range(GH):
        for x in range(GW):
            if g.pt(x, y) != 1:
                continue
            if (x + .5 - (hx - R * .4)) ** 2 + (y + .5 - (hy - Ry * .42)) ** 2 <= (R * .24) ** 2 + .6:
                g.set(x, y, "h")
    own = traits.grown(look.stage)
    if own:
        traits.shape(g, v.id, x0, hx, hy, R, YB + 1, lying)
    if not own or not (traits.has_tail(v.id) or v.id in traits.traits_art.BODY):      # 有自己的尾巴或身形：動的是那個
        limbs.wag(g, look.tail)
    # 身體上緣的亮點
    x = GW if own and v.id in traits.traits_art.FLAT else x0 + 2
    while x < hx - R:
        for y in range(GH):
            if g.pt(x, y) == 2:
                g.set(x, y, "h")
                break
        x += 2
    # 花紋
    pat = v.pattern
    if pat:
        for y in range(GH):
            for x in range(GW):
                c, pt = g.get(x, y), g.pt(x, y)
                if not pt or c not in ("b", "r"):
                    continue
                if pat == "dots" and (x * 5 + y * 7) % 11 == 0:
                    g.set(x, y, "x")
                elif pat == "seeds" and (x * 7 + y * 3) % 9 == 0 and pt == 2:
                    g.set(x, y, "x")
                elif pat == "stars" and (x * 3 + y * 5) % 13 == 0:
                    g.set(x, y, "x")
                elif pat == "goldDots" and (x * 5 + y * 3) % 10 == 0 and pt == 2:
                    g.set(x, y, "x")
        if pat == "cow":
            for cx, cy, rr in ((x0 + Lt * .35, YB - 2.5, 2.3), (hx - R * .75, hy - Ry * .35, 1.6),
                               (x0 + Lt * .75, YB - 4.5, 1.6)):
                for y in range(GH):
                    for x in range(GW):
                        if g.pt(x, y) and (x + .5 - cx) ** 2 + ((y + .5 - cy) * 1.2) ** 2 <= rr * rr:
                            g.set(x, y, "x")
        if pat == "rainbow":
            rb = "ROYGUV"
            for y in range(GH):
                for x in range(GW):
                    if g.pt(x, y) == 2 and g.get(x, y) == "r":
                        g.set(x, y, rb[int(((neck - x) / 3) % 6)])
    birthmarks.body(g, look.mark, look.variety)
    # 衣服：只畫在頭後面的身體
    cl = catalog.ITEM_BY_ID.get(look.cloth) if look.cloth else None
    if cl is not None and cl.slot == "cloth":
        xa, xb = _r(hx - R * .7 - Lt * .62), _r(hx - R * .55)
        top: dict = {}
        bot: dict = {}
        for y in range(GH):
            for x in range(xa, xb + 1):
                if g.pt(x, y) != 2:
                    continue
                g.set(x, y, "2" if g.get(x, y) == "s" else "1")
                top.setdefault(x, y)
                bot[x] = y
        xs = sorted(top)
        if xs:
            mid = xs[len(xs) // 2]
            if cl.deco == "coat":
                cx = xs[-1]
                for y in range(top[cx], top[cx] + 3):
                    g.set(cx, y, "3")
                g.set(mid, bot[mid] - 2, "3")
                g.set(mid + 1, bot[mid] - 2, "3")
            elif cl.deco == "pocket":
                for dx in (-1, 0, 1):
                    g.set(mid + dx, bot[mid] - 1, "3")
            elif cl.deco == "stripe":
                for x in xs:
                    g.set(x, bot[x] - 1, "3")
            elif cl.deco == "band":
                for x in xs:
                    g.set(x, _r((top[x] + bot[x]) / 2), "3" if x % 2 else "1")
            elif cl.deco == "dots":
                for x in xs:
                    for y in range(top[x], bot[x]):
                        if (x * 3 + y * 5) % 7 == 0:
                            g.set(x, y, "3")
            elif cl.deco == "sailor":                    # 領子一片藍，下襬一條線
                for x in xs:
                    g.set(x, bot[x] - 1, "3")
                for x in xs[-3:]:
                    for y in range(top[x], top[x] + 3 + (x == xs[-1])):
                        g.set(x, y, "3")
            elif cl.deco == "buttons" and len(xs) >= 2:
                cx = xs[-2]
                for y in range(top[cx] + 1, bot[cx], 2):
                    g.set(cx, y, "3")
    # 腳（2 像素寬），走路時前後交替抬腳
    ft = catalog.ITEM_BY_ID.get(look.feet) if look.feet else None
    sock = ft is not None and "5" in ft.colors
    shoe = ft is not None and "7" in ft.colors
    floats = own and v.id in traits.FLOATS and ft is None
    for k in range(0 if lying or floats else n):
        lx = _r(hx - R * 1.55 + (R * 2.05) * k / (n - 1))
        lift = look.walk and ((k + look.frame) % 2 == 1)
        foot_y = YB + 1 if lift else YB + 2
        for dx in range(2):
            x = lx + dx
            y0 = YB + 1
            for y in range(YB + 1, 0, -1):
                if g.pt(x, y):
                    y0 = y + 1
                    break
            for y in range(y0, foot_y):
                g.set(x, y, ("5" if y % 2 else "6") if sock else "l", 3)
            g.set(x, foot_y, ("8" if dx else "7") if shoe else "f", 3)
        if shoe:
            g.set(lx + 2, foot_y, "7", 3)
    # 臉
    big = look.stage >= 3
    eh = 3 if big else 2
    e1 = _r(hx - R * .18)
    e2 = e1 + (4 if big else 3)
    ey = _r(hy - Ry * .28)
    my, mx = ey + eh, e1 + 2
    mood = look.mood
    turn, lift = GAZE.get(look.gaze, (0, 0)) if mood in faces.GAZING else (0, 0)
    birthmarks.face(g, look.mark, look.variety, e1, e2, ey, eh, my)

    def eye(ex: int) -> None:
        if faces.eye(g, mood, ex + turn, ey + lift, eh, ex == e2):
            return
        if mood == "happy":
            g.set(ex, ey + 1, "e")
            g.set(ex + 1, ey, "e")
            g.set(ex + 2, ey + 1, "e")
        elif mood in ("sleep", "yawn"):
            g.set(ex, ey + eh - 1, "e")
            g.set(ex + 1, ey + eh - 1, "e")
        elif mood == "sad":
            for j in range(1, eh):
                g.set(ex, ey + j, "e")
                g.set(ex + 1, ey + j, "e")
            g.set(ex + 1, ey + 1, "w")
        else:
            x, y = ex + turn, ey + lift
            for j in range(eh):
                g.set(x, y + j, "e")
                g.set(x + 1, y + j, "e")
            if mood != "wow":
                g.set(x, y, "w")
                if big:
                    g.set(x + 1, y + 2, "w")

    eye(e1)
    eye(e2)
    if mood == "sad":
        g.set(e1, my, "Z")
    if mood != "sleep":
        g.set(e1 - 2, my, "p")
        g.set(e1 - 1, my, "p")
        if g.pt(e2 + 2, my) == 1:
            g.set(e2 + 2, my, "p")
    if mood in ("chomp", "wow"):
        g.set(mx, my, "m")
        g.set(mx + 1, my, "m")
        g.set(mx, my + 1, "t")
        g.set(mx + 1, my + 1, "m")
    elif mood == "yawn":
        for dx, dy, c in ((0, 0, "m"), (1, 0, "m"), (-1, 1, "m"), (0, 1, "t"), (1, 1, "t"), (2, 1, "m"), (0, 2, "m"), (1, 2, "m")):
            g.set(mx + dx, my + dy, c)
    elif mood == "happy":
        g.set(mx, my, "m")
        g.set(mx + 1, my, "m")
        g.set(mx, my + 1, "t")
    elif mood == "sad":
        g.set(mx + 1, my, "m")
        g.set(mx, my + 1, "m")
        g.set(mx + 2, my + 1, "m")
    elif faces.mouth(g, mood, mx, my):
        pass
    elif big:
        g.set(mx, my, "m")
        g.set(mx + 1, my + 1, "m")
        g.set(mx + 2, my, "m")
    else:
        g.set(mx, my, "m")
    if v.nose:
        g.set(_r(hx + R) - 1, my - 1, "O")
        g.set(_r(hx + R), my - 1, "O")
    if look.acc == "mask":
        for y in range(my, _r(hy + Ry * .62) + 1):
            for x in range(e1 - 2, GW):
                if g.pt(x, y) == 1:
                    g.set(x, y, "N" if y == my + 1 else "M")
        for x in range(_r(hx - R * .6), e1 - 2):
            g.set(x, my, "N")
    if look.acc == "scarf":
        sx = _r(hx - R) - 1
        for x in range(sx, sx + 3):
            for y in range(GH):
                if g.pt(x, y) in (1, 2):
                    g.set(x, y, "R" if y % 2 else "D")
        by = 0
        for y in range(GH - 1, 0, -1):
            if g.pt(sx - 1, y):
                by = y
                break
        g.set(sx - 1, by - 2, "R")
        g.set(sx - 2, by - 1, "R")
        g.set(sx - 2, by, "D")
    if v.ears and not look.hat:
        bunny = catalog.ITEM_BY_ID["bunny"].rows
        # 兔耳朵帽子的圖去掉輪廓,讓下面的輪廓步驟把耳朵和頭一起描邊(看起來是長出來的)
        _stamp(g, limbs.ears([r.replace("o", ".") for r in bunny], "bunny", look.ears), _r(hx - .5), _r(hy - Ry) + 1)
    if own:
        if v.id != "sesame":                                 # 芝麻球站著時身體就是那一顆
            traits.tail(g, v.id, x0 + 2, YB - 2, look.tail)
        if not look.hat:
            traits.head(g, v.id, _r(hx - .5), _r(hy - Ry), look.ears)
    if v.leaf and not look.hat and not own:
        tx, ty = _r(hx - 1), _r(hy - Ry)
        for dx, dy, c in ((0, -1, "G"), (1, -1, "g"), (-1, -2, "G"), (2, -2, "G"), (0, -2, "g")):
            g.set(tx + dx, ty + dy, c)
    _outline(g)
    # 疊在輪廓上面的配件
    if look.acc in ("glasses", "shades"):
        for ex in (e1, e2):
            for y in range(ey - 1, ey + eh + 1):
                for x in range(ex - 1, ex + 3):
                    edge = y in (ey - 1, ey + eh) or x in (ex - 1, ex + 2)
                    if look.acc == "shades" or edge:
                        g.set(x, y, "k")
            if look.acc == "shades":
                g.set(ex, ey, "w")
        for x in range(e1 + 3, e2 - 1):
            g.set(x, ey, "k")
        g.set(e1 - 2, ey, "k")
        g.set(e1 - 3, ey - 1, "k")
    if look.acc == "bowtie":
        _stamp(g, ("R.R", "RDR", "R.R"), _r(hx - R * .8), _r(hy + Ry * .75))
    hat = catalog.ITEM_BY_ID.get(look.hat) if look.hat else None
    if hat is not None and hat.rows:
        cx = _r(hx - .5)
        ht = 0
        for y in range(GH):
            if g.pt(cx, y) == 1:
                ht = y
                break
        _stamp(g, hat.rows, cx, ht + 1)


def render(look: Look) -> Sprite:
    """產生一張寵物圖（朝右）。"""
    from . import backs, poses
    g = _Grid(GW, GH)
    draw = poses.DRAW.get(look.pose)
    if draw is not None:
        draw(g, look)
    elif look.stage == 0:
        _egg(g, look)
    else:
        _body(g, look)
    backs.wear(g, look)
    pal = palette_for(look)
    if look.pose == poses.PILLOW:
        pal.update(poses.PILLOW_COLOURS)
    if look.cover:
        from . import seasons
        pal.update(seasons.COLOURS)
    item_outline = pal["o"]
    px = []
    if look.pose == poses.LOAF:                          # 沒有腳，整隻往下兩格貼著地面
        g.a = [None] * (GW * 2) + g.a[:-GW * 2]
    for c in g.a:
        if c is None:
            px.append(None)
        else:
            px.append(pal.get(c, item_outline))
    out = Sprite(GW, GH, px)
    return out.squashed(look.sy, BASELINE_ROW) if draw is not None and look.sy != 1 else out


def render_rows(rows, outline: str = ITEM_OUTLINE) -> Sprite:
    """食物/特效等小圖（字元格子）→ Sprite。"""
    w = max(len(r) for r in rows)
    pal = dict(BASE_PAL)
    pal["o"] = outline
    px: list = []
    for r in rows:
        line = [pal.get(c) if c != "." else None for c in r]
        line.extend([None] * (w - len(line)))
        px.extend(line)
    return Sprite(w, len(rows), px)


def silhouette(sp: Sprite, color: str = "#8c9796") -> Sprite:
    """圖鑑還沒解鎖的剪影。"""
    return Sprite(sp.w, sp.h, [color if c else None for c in sp.px])


def body_extent(stage: int, variety: str) -> tuple[float, float]:
    """（半寬， 高） 以像素格為單位，給點擊判定/對話氣泡位置用。"""
    if stage == 0:
        return 7.0, 16.0
    st = catalog.STAGES[stage]
    v = catalog.VARIETY_BY_ID.get(variety, catalog.VARIETIES[0])
    lt = st.Lt * .5 if v.short else st.Lt
    return lt / 2 + st.R + 2, st.R * 2 + 6
