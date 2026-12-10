# -*- coding: utf-8 -*-
"""跳棋的高畫質棋盤與玻璃彈珠(使用者 2026-12-10:要精緻、細緻度高)。

全部用 Pillow 即時畫(超取樣後縮小 → 抗鋸齒),沒有外部圖檔:
  - 棋盤:胡桃木六角星、外緣斜面與投影、三個座位的三角區嵌色並鑲金線、中央六角形細線雕花,
    121 個洞各有凹陷陰影與下緣反光。
  - 彈珠:玻璃球的放射漸層、內部一道彩帶、左上高光與小亮點、右下反光、落地陰影;
    另有發光版(選取、到家慶祝)與半透明版(可以走的位置)。
Pillow 不能用時回傳 None,視窗退回 Tk 畫法。
"""
from __future__ import annotations

import math

from .. import cardart
from . import checkers as ck

SQ3 = math.sqrt(3) / 2
MAX_WORK = 4_000_000                         # 棋盤工作圖最多幾個像素(約 16 MB 一層)
# 彈珠顏色:亮、主色、暗、彩帶
PALETTE = {"ruby": ("#ffb3a7", "#e0312b", "#5e0909", "#ffd0c4"),
           "sapphire": ("#b8dcff", "#2368d0", "#0a2560", "#cfe8ff"),
           "emerald": ("#bff0c8", "#25a356", "#073d1c", "#d8ffe0"),
           "gold": ("#fff3c4", "#e0a81c", "#6b4300", "#fff8dc")}
SEAT_TINT = {"ruby": "#c0392b", "sapphire": "#2c6fd1", "emerald": "#2a9a57"}


def _lut(fn) -> list:
    """灰階對照表(0–255 → 0–255);給 Image.point 用,型別檢查也看得懂。"""
    return [max(0, min(255, int(fn(v)))) for v in range(256)]


def cell_xy(i: int, gap: float) -> tuple:
    """洞 i 相對棋盤中心的位置(下方是 z 大的那一邊)。"""
    x, _y, z = ck.CELLS[i]
    return gap * (x + z / 2), gap * SQ3 * z


def _cube_xy(c: tuple, gap: float) -> tuple:
    return gap * (c[0] + c[2] / 2), gap * SQ3 * c[2]


def _star(gap: float, grow: float) -> list:
    """六角星外框的兩個三角形(頂點往外推 grow,單位:洞距)。"""
    tris = []
    for verts in (((4, 4, -8), (4, -8, 4), (-8, 4, 4)), ((-4, -4, 8), (-4, 8, -4), (8, -4, -4))):
        pts = []
        for v in verts:
            px, py = _cube_xy(v, gap)
            r = math.hypot(px, py)
            k = (r + grow * gap) / r
            pts.append((px * k, py * k))
        tris.append(pts)
    return tris


def board_size(gap: float) -> tuple:
    """棋盤圖(含邊與陰影)的寬高,中心在正中間。"""
    return round(gap * 16.6), round(gap * 17.2)


def _board(gap: float, seats: tuple):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    bw, bh = board_size(gap)
    # 工作圖的倍率:平常超取樣最多 3 倍;棋盤很大(4K、5K 全螢幕)時可以小於 1,先畫小再放大到目標尺寸,
    # 每一層都不超過 MAX_WORK 像素(外審第 1、2 輪)
    k = min(3.0, math.sqrt(MAX_WORK / max(1, bw * bh)))
    g = gap * k
    W_, H_ = max(2, int(bw * k)), max(2, int(bh * k))
    cx, cy = W_ / 2, H_ / 2

    def shape(grow: float, fill: int = 255):
        m = Image.new("L", (W_, H_), 0)
        d = ImageDraw.Draw(m)
        for tri in _star(g, grow):
            d.polygon([(cx + x, cy + y) for x, y in tri], fill=fill)
        return m

    outer, inner = shape(1.55), shape(1.2)
    img = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    sh = outer.filter(ImageFilter.GaussianBlur(g * .35))  # 投影(往右下)
    shadow = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    shadow.putalpha(sh.point(_lut(lambda v: v * .55)))
    img.alpha_composite(shadow, (round(g * .18), round(g * .3)))
    wood_dark = cardart._wood(W_, H_, "#5b3417", "#2e180a", seed=17).convert("RGBA")     # 外緣:深色胡桃木
    wood_dark.putalpha(outer)
    img.alpha_composite(wood_dark)
    # 斜面:外緣往內一圈,上亮下暗
    bevel = ImageChops.subtract(outer, inner)
    lit = Image.new("RGBA", (W_, H_), cardart._rgb("#c99a62") + (0,))
    grad = Image.linear_gradient("L").resize((W_, H_)).point(_lut(lambda v: 150 - v * .55))
    lit.putalpha(ImageChops.multiply(bevel, grad))
    img.alpha_composite(lit)
    top = cardart._wood(W_, H_, "#b07a45", "#7a4b23", seed=23).convert("RGBA")          # 棋面:淺色胡桃木
    glow = Image.radial_gradient("L").resize((W_, H_)).point(_lut(lambda v: (255 - v) * .35))
    hi = Image.new("RGBA", (W_, H_), cardart._rgb("#f3d2a2") + (0,))
    hi.putalpha(glow)
    top.alpha_composite(hi)
    top.putalpha(inner)
    img.alpha_composite(top)
    d = ImageDraw.Draw(img)
    for tri in _star(g, 1.2):                            # 棋面外緣的金線
        d.line([(cx + x, cy + y) for x, y in tri + [tri[0]]], fill=cardart._rgb("#e6c27a"), width=max(1, round(k * 1.2)),
               joint="curve")
    # 座位的三角區:嵌色 + 金線;要去的對面三角區(沒有人坐的話)淡淡染同一色
    homes = {h for h, _c in seats}
    corners = [(h, c, 95) for h, c in seats] + [((h[0], -h[1]), c, 45) for h, c in seats if (h[0], -h[1]) not in homes]
    for home, color, strength in corners:
        cells = sorted(ck.CORNERS[home])
        pts = [_cube_xy(ck.CELLS[i], g) for i in cells]
        far = max(pts, key=lambda p: math.hypot(*p))
        rest = sorted(pts, key=lambda p: -math.hypot(p[0] - far[0], p[1] - far[1]))[:2]
        tri = [far] + rest
        cxm, cym = sum(p[0] for p in tri) / 3, sum(p[1] for p in tri) / 3
        tri = [(cxm + (x - cxm) * 1.42, cym + (y - cym) * 1.42) for x, y in tri]
        m = Image.new("L", (W_, H_), 0)
        ImageDraw.Draw(m).polygon([(cx + x, cy + y) for x, y in tri], fill=strength)
        tint = Image.new("RGBA", (W_, H_), cardart._rgb(SEAT_TINT[color]) + (0,))
        tint.putalpha(ImageChops.multiply(m, inner))
        img.alpha_composite(tint)
        ImageDraw.Draw(img).polygon([(cx + x, cy + y) for x, y in tri], outline=cardart._rgb("#e9c983"),
                                    width=max(1, round(k * 1.4)))
    # 中央六角形的雕花細線
    d = ImageDraw.Draw(img)
    for rr, wdt in ((4.55, 1.3), (4.35, .7)):
        hexa = [(cx + rr * g * math.cos(math.pi / 6 + j * math.pi / 3), cy + rr * g * math.sin(math.pi / 6 + j * math.pi / 3))
                for j in range(7)]
        d.line(hexa, fill=cardart._rgb("#d9b47a"), width=max(1, round(k * wdt)))
    for j in range(6):                                   # 中心的星芒
        a = j * math.pi / 3 + math.pi / 6
        d.line((cx, cy, cx + math.cos(a) * g * 1.25, cy + math.sin(a) * g * 1.25), fill=cardart._rgb("#c99a5c"),
               width=max(1, round(k * .8)))
    # 洞:外圈反光、凹陷、底部陰影
    hr = g * .3
    for i in range(len(ck.CELLS)):
        x, y = _cube_xy(ck.CELLS[i], g)
        x, y = cx + x, cy + y
        d.ellipse((x - hr * 1.22, y - hr * 1.1, x + hr * 1.22, y + hr * 1.34), fill=cardart._rgb("#e9c690"))
        d.ellipse((x - hr * 1.12, y - hr * 1.12, x + hr * 1.12, y + hr * 1.12), fill=cardart._rgb("#4a2a12"))
        d.ellipse((x - hr, y - hr * .92, x + hr, y + hr * 1.02), fill=cardart._rgb("#2a1608"))
        d.ellipse((x - hr * .7, y + hr * .1, x + hr * .7, y + hr * .95), fill=cardart._rgb("#3d2412"))
    return img.resize((bw, bh), Image.Resampling.LANCZOS)


def board(gap_px: float, seats: tuple):
    """整張棋盤(RGBA);seats = ((home, color), …)。不進共用快取,視窗自己留目前這張。"""
    try:
        return _board(max(6.0, round(gap_px, 2)), tuple(seats))
    except Exception as e:  # noqa: BLE001
        cardart.last_error = f"checkers board: {e!r}"
        return None


def _marble(color: str, dpx: int, mode: str):
    from PIL import Image, ImageDraw, ImageFilter
    light, main, dark, band = PALETTE[color]
    k = cardart.SS
    p = cardart.pad(dpx) + (round(dpx * .25) if mode == "glow" else 0)
    n = (dpx + 2 * p) * k
    c, r = n / 2, dpx * k / 2
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    if mode == "glow":                                   # 外圈光暈
        halo = Image.new("L", (n, n), 0)
        ImageDraw.Draw(halo).ellipse((c - r * 1.45, c - r * 1.45, c + r * 1.45, c + r * 1.45), fill=210)
        halo = halo.filter(ImageFilter.GaussianBlur(r * .28))
        hl = Image.new("RGBA", (n, n), cardart._rgb(light) + (0,))
        hl.putalpha(halo)
        img.alpha_composite(hl)
    if mode != "ghost":                                  # 落地陰影
        sh = Image.new("L", (n, n), 0)
        ImageDraw.Draw(sh).ellipse((c - r * .92, c + r * .45, c + r * 1.05, c + r * 1.12), fill=150)
        sh = sh.filter(ImageFilter.GaussianBlur(r * .16))
        shadow = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        shadow.putalpha(sh)
        img.alpha_composite(shadow)
    ball = Image.new("L", (n, n), 0)
    ImageDraw.Draw(ball).ellipse((c - r, c - r, c + r, c + r), fill=255)
    # 放射漸層:左上亮、外緣暗
    gsz = int(r * 2.9)
    grad = Image.radial_gradient("L").resize((gsz, gsz))
    body = Image.new("RGB", (n, n), cardart._rgb(dark))
    body.paste(Image.composite(Image.new("RGB", (gsz, gsz), cardart._rgb(dark)),
                               Image.new("RGB", (gsz, gsz), cardart._rgb(main)), grad.point(_lut(lambda v: v * 1.25))),
               (int(c - r * 1.75), int(c - r * 1.75)))
    body = body.convert("RGBA")
    # 內部一道彩帶(玻璃裡的花)
    swirl = Image.new("L", (n, n), 0)
    sd = ImageDraw.Draw(swirl)
    sd.arc((c - r * .75, c - r * .55, c + r * .9, c + r * .95), 200, 340, fill=170, width=max(1, int(r * .2)))
    sd.arc((c - r * .55, c - r * .2, c + r * .6, c + r * .8), 20, 150, fill=110, width=max(1, int(r * .12)))
    swirl = swirl.filter(ImageFilter.GaussianBlur(r * .07))
    bl = Image.new("RGBA", (n, n), cardart._rgb(band) + (0,))
    bl.putalpha(swirl)
    body.alpha_composite(bl)
    # 右下反光(光線穿過玻璃)
    rim = Image.new("L", (n, n), 0)
    ImageDraw.Draw(rim).arc((c - r * .86, c - r * .86, c + r * .86, c + r * .86), 10, 110, fill=150,
                            width=max(1, int(r * .16)))
    rim = rim.filter(ImageFilter.GaussianBlur(r * .08))
    rl = Image.new("RGBA", (n, n), cardart._rgb(light) + (0,))
    rl.putalpha(rim)
    body.alpha_composite(rl)
    # 左上高光 + 小亮點
    spec = Image.new("L", (n, n), 0)
    ImageDraw.Draw(spec).ellipse((c - r * .66, c - r * .74, c - r * .02, c - r * .3), fill=200)
    spec = spec.filter(ImageFilter.GaussianBlur(r * .1))
    wl = Image.new("RGBA", (n, n), (255, 255, 255, 0))
    wl.putalpha(spec)
    body.alpha_composite(wl)
    ImageDraw.Draw(body).ellipse((c - r * .5, c - r * .62, c - r * .3, c - r * .44), fill=(255, 255, 255, 245))
    edge = Image.new("L", (n, n), 0)                     # 外緣一圈暗線(立體)
    ImageDraw.Draw(edge).ellipse((c - r, c - r, c + r, c + r), outline=255, width=max(1, int(r * .06)))
    el = Image.new("RGBA", (n, n), cardart._rgb(dark) + (0,))
    el.putalpha(edge.point(_lut(lambda v: v * .7)))
    body.alpha_composite(el)
    alpha = ball if mode != "ghost" else ball.point(_lut(lambda v: v * .42))
    body.putalpha(alpha)
    img.alpha_composite(body)
    return img.resize((dpx + 2 * p, dpx + 2 * p), Image.Resampling.LANCZOS)


def marble(color: str, dpx: int, mode: str = "plain"):
    """玻璃彈珠(RGBA,含透明邊);mode = plain / glow(發光)/ ghost(半透明,可以走的位置)。"""
    if color not in PALETTE:
        color = "gold"
    return cardart._remember(("ckmarble", color, int(dpx), mode),
                             lambda: _marble(color, max(8, int(dpx)), mode))
