"""骰子撲克、拉霸、推理晚宴、五子棋的圖（使用者 2026-12-24：畫面要跟跳棋一樣細緻）。

跟 `cardart` 一樣用 Pillow 即時畫大張再縮小，沒有圖檔；Pillow 不能用時回傳 None，視窗改用 Tk 畫。
圖四周有 `cardart.pad` 的透明邊放陰影，用 `cardart.draw_image` 貼。
"""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from . import cardart

_SS = cardart.SS
PIPS = {1: ((.5, .5),), 2: ((.27, .27), (.73, .73)), 3: ((.27, .27), (.5, .5), (.73, .73)),
        4: ((.27, .27), (.73, .27), (.27, .73), (.73, .73)), 5: ((.27, .27), (.73, .27), (.5, .5), (.27, .73), (.73, .73)),
        6: ((.27, .24), (.73, .24), (.27, .5), (.73, .5), (.27, .76), (.73, .76))}


def _cached(name: str, make: Callable[[], Any], *key: Any) -> Any:
    return cardart._remember((name, *key), make)


def _small(big: Any, k: int = _SS) -> Any:
    from PIL import Image
    return big.resize((big.width // k, big.height // k), Image.Resampling.LANCZOS)


def _times(share: float) -> list[int]:
    return [round(v * share) for v in range(256)]


def _fine(w: int, h: int) -> int:
    """先畫幾倍大再縮小。大面板用 2 倍就夠平滑，4 倍要一秒多。"""
    return _SS if w * h < 40_000 else 2


def _plate(w: int, h: int, top: str, bottom: str, edge: str, radius: float, lift: float, glow: bool = False, like: int = 0) -> tuple[Any, int, int]:
    """圓角、上亮下暗、有陰影的一塊；回傳 (大圖, 透明邊, 放大倍數)。`radius`、`lift` 是像素。

    `like`：之後要拉寬成這麼寬，透明邊和倍數照那個寬度算。"""
    from PIL import Image, ImageDraw, ImageFilter
    k = _fine(like or w, h)
    pad = cardart.pad(like or w) * k
    big = Image.new("RGBA", (w * k + 2 * pad, h * k + 2 * pad))
    box = pad, pad, pad + w * k - 1, pad + h * k - 1
    r = radius * k
    shadow = Image.new("L", big.size)
    if glow:
        ImageDraw.Draw(shadow).rounded_rectangle([v + d * 3 * k for v, d in zip(box, (-1, -1, 1, 1), strict=True)], r + 3 * k, fill=255)
        big.paste(cardart._rgb("#ffce40"), (0, 0), shadow.filter(ImageFilter.GaussianBlur(pad * .3)))
        shadow = Image.new("L", big.size)
    ImageDraw.Draw(shadow).rounded_rectangle((box[0], box[1] + lift * k, box[2], box[3] + lift * k), r, fill=120)
    layer = Image.new("RGBA", big.size, (0, 0, 0, 255))
    layer.putalpha(shadow.filter(ImageFilter.GaussianBlur(max(1.0, lift * k * .8))))
    big.alpha_composite(layer)
    mask = Image.new("L", big.size)
    ImageDraw.Draw(mask).rounded_rectangle(box, r, fill=255)
    face = Image.new("RGB", big.size, cardart._rgb(top))
    face.paste(cardart._vgrad((w * k, h * k), top, bottom), (pad, pad))
    big.paste(face, (0, 0), mask)
    ImageDraw.Draw(big).rounded_rectangle(box, r, outline=cardart._rgb(edge), width=max(1, round(k * 1.2)))
    return big, pad, k


_ENDS = 96                      # 圓角加陰影一邊不到 40 像素


def panel(w: int, h: int, top: str = "#fbf5e6", bottom: str = "#f1e6cd", edge: str = "#c9b48a") -> Any:
    """一張紙：計分表、筆記、說明的底。寬的只畫兩端，中間每一直行都一樣，照著重複。"""
    def make() -> Any:
        short = min(w, _ENDS)
        big, _pad, k = _plate(short, h, top, bottom, edge, 9, 4, like=w)
        ends = _small(big, k)
        if short == w:
            return ends
        from PIL import Image
        half, extra = ends.width // 2, w - short
        out = Image.new("RGBA", (ends.width + extra, ends.height))
        out.paste(ends.crop((0, 0, half, ends.height)), (0, 0))
        out.paste(ends.crop((half, 0, half + 1, ends.height)).resize((extra, ends.height), Image.Resampling.NEAREST), (half, 0))
        out.paste(ends.crop((half, 0, ends.width, ends.height)), (half + extra, 0))
        return out
    return _cached("panel", make, w, h, top, bottom, edge)


def draw_panel(win: Any, x: float, y: float, w: float, h: float, *colours: str, tag: str = "") -> None:
    wpx, hpx = cardart.px(win, w), cardart.px(win, h)
    if not cardart.draw_image(win, x, y, panel(wpx, hpx, *colours), wpx, tag):
        win.cv.create_rectangle(x, y, x + w, y + h, fill=colours[0] if colours else "#f6eeda", outline=colours[2] if colours else "#c9b48a", tags=tag)


def draw_over(win: Any, tag: str, w: float, h: float, *colours: str, name: str) -> None:
    """在 `draw_panel` 畫好的 `tag` 上面蓋一塊一樣大、別的顏色的，叫 `name`。整個畫面已經放大到定位以後用。"""
    cv, at = win.cv, win.cv.coords(tag)
    if len(at) == 2:
        photo = cardart._photos(win).get(panel(cardart.px(win, w), cardart.px(win, h), *colours))
        if photo is not None:
            cv.create_image(*at, image=photo, anchor="nw", tags=name)
    elif at:
        cv.create_rectangle(*at, fill=colours[0], outline=colours[2], tags=name)
    if cv.find_withtag(name):
        cv.tag_raise(name, tag)


def button(win: Any, x: float, y: float, w: float, h: float, text: str, size: float, on: bool = True) -> None:
    """畫布上的大按鈕；`on` 是按得下去。"""
    from .game_window import FONT
    colours = ("#c4503f", "#9c3728", "#7d2a1e") if on else ("#8f8a80", "#7c776e", "#6b665e")
    draw_panel(win, x, y, w, h, *colours)
    win.cv.create_text(x + w / 2, y + h / 2, text=text, fill="#ffffff" if on else "#d8d3c8", font=(FONT, win.fs(size), "bold"))


# ── 骰子 ──────────────────────────────────────────────────────────────

def shade(w: int, h: int) -> Any:
    """飛在桌面上方的東西留在桌上的影子：軟邊，方的牌是圓角、圓的棋子是圓。`w`、`h` 是那張圖（含透明邊）的大小。"""
    def make() -> Any:
        from PIL import Image, ImageDraw, ImageFilter
        small = Image.new("L", (max(4, w // 2), max(4, h // 2)))
        edge = min(small.size) * .16
        box = edge, edge, small.width - edge, small.height - edge
        ImageDraw.Draw(small).rounded_rectangle(box, min(small.size) * (.4 if abs(w - h) <= .08 * w else .06), fill=105)
        out = Image.new("RGBA", (w, h), (6, 10, 8, 0))
        out.putalpha(small.filter(ImageFilter.GaussianBlur(edge * .45)).resize((w, h)))
        return out
    return _cached("shade", make, w, h)


def die(face: int, size: int, held: bool = False) -> Any:
    def make() -> Any:
        from PIL import ImageDraw
        big, pad, k = _plate(size, size, "#ffffff", "#e6e0d2", "#b9b19f", size * .2, size * .06, held)
        d = ImageDraw.Draw(big)
        r = size * k * (.13 if face == 1 else .092)
        for px, py in PIPS[face]:
            x, y = pad + px * size * k, pad + py * size * k
            ink, deep = ("#c62828", "#8e1616") if face in (1, 4) else ("#2a3036", "#0f1316")
            d.ellipse((x - r, y - r * .94, x + r, y + r * 1.1), fill="#ffffff")       # 下緣反光，看起來是凹的
            d.ellipse((x - r, y - r, x + r, y + r), fill=deep)
            d.ellipse((x - r * .86, y - r * .7, x + r * .86, y + r * .98), fill=ink)
        return _small(big, k)
    return _cached("die", make, face, size, held)


# ── 拉霸 ──────────────────────────────────────────────────────────────

def _gold(d: Any, points: list[tuple[float, float]], fill: str, line: float) -> None:
    d.polygon(points, fill=fill)
    d.line([*points, points[0], points[1]], fill="#8a5a12", width=round(line), joint="curve")


def _star(d: Any, n: float) -> None:
    points = [(n / 2 + math.sin(k * math.pi / 5) * n * (.44 if k % 2 == 0 else .2), n * .53 - math.cos(k * math.pi / 5) * n * (.44 if k % 2 == 0 else .2))
              for k in range(10)]
    _gold(d, points, "#f3bf2f", n * .025)
    for k in range(0, 10, 2):
        d.polygon([(n / 2, n * .53), points[k], points[(k + 1) % 10]], fill="#ffe08a")


def _bell(d: Any, n: float) -> None:
    d.ellipse((n * .42, n * .72, n * .58, n * .88), fill="#8a5a12")
    curve = [(math.sin(t * math.pi / 24) * n * .2, n * (.36 - math.cos(t * math.pi / 24) * .2)) for t in range(13)]
    side = [*curve, (n * .24, n * .56), (n * .36, n * .72)]
    _gold(d, [(n / 2 + x, y) for x, y in side] + [(n / 2 - x, y) for x, y in reversed(side)], "#f0b52c", n * .025)
    d.line([(n * .4, n * .32), (n * .35, n * .54)], fill="#ffe9a8", width=round(n * .05))
    d.rounded_rectangle((n * .12, n * .69, n * .88, n * .77), n * .04, fill="#d99a1d", outline="#8a5a12", width=round(n * .02))
    d.ellipse((n * .44, n * .1, n * .56, n * .22), fill="#d99a1d", outline="#8a5a12", width=round(n * .02))


def _cherry(d: Any, n: float) -> None:
    for x in (.3, .68):
        d.line([(n * .56, n * .12), (n * (x + .56) / 2.0, n * .3), (n * x, n * .55)], fill="#5b8a3a", width=round(n * .035), joint="curve")
    d.polygon([(n * .56, n * .13), (n * .72, n * .07), (n * .9, n * .16), (n * .74, n * .25)], fill="#6faa48")
    for x, y in ((.3, .66), (.68, .7)):
        r = n * .19
        d.ellipse((n * x - r, n * y - r, n * x + r, n * y + r), fill="#c4213a", outline="#7c0f20", width=round(n * .02))
        d.ellipse((n * x - r * .6, n * y - r * .65, n * x - r * .05, n * y - r * .15), fill="#f59aa6")


def symbol(name: str, size: int) -> Any:
    """轉輪上的一格圖（正方形、透明底）。"""
    def make() -> Any:
        from PIL import Image, ImageDraw
        n = size * _SS
        if name == "小蟎":
            from .desk_pet import catalog, nest, sprites
            mite = nest.cells(sprites.Look(catalog.ADULT, "cream", "happy", hat="crown"), False)
            k = size / max(mite.width, mite.height)                                  # 先放大成清楚的方格，再縮到剛好
            image = Image.new("RGBA", (size, size))
            mite = mite.resize((mite.width * 8, mite.height * 8), Image.Resampling.NEAREST).resize(
                (max(1, round(mite.width * k)), max(1, round(mite.height * k))), Image.Resampling.LANCZOS)
            image.alpha_composite(mite, ((size - mite.width) // 2, (size - mite.height) // 2))
            return image
        image = Image.new("RGBA", (n, n))
        d = ImageDraw.Draw(image)
        if name == "7":
            font = cardart._serif(round(n * .95))
            d.text((n / 2, n * .5), "7", font=font, anchor="mm", fill="#d32a2a", stroke_width=round(n * .03), stroke_fill="#7a1010")
        elif name == "BAR":
            d.rounded_rectangle((n * .04, n * .3, n * .96, n * .7), n * .07, fill="#26323a", outline="#d9a441", width=round(n * .035))
            d.text((n / 2, n * .5), "BAR", font=cardart._serif(round(n * .28)), anchor="mm", fill="#ffe08a")
        else:
            {"星星": _star, "鈴鐺": _bell, "櫻桃": _cherry}[name](d, n)
        return _small(image)
    return _cached("slot", make, name, size)


def reel(w: int, h: int) -> Any:
    """轉輪的白底：中間亮、上下暗，像圓筒。"""
    def make() -> Any:
        from PIL import Image
        rows = [round(255 * (1 - .62 * abs(2 * y / max(1, h - 1) - 1) ** 2.6)) for y in range(h)]
        shade = Image.frombytes("L", (1, h), bytes(rows)).resize((w, h))
        return Image.merge("RGBA", (shade, shade.point(_times(.985)), shade.point(_times(.94)), Image.new("L", (w, h), 255)))
    return _cached("reel", make, w, h)


def cabinet(w: int, h: int, holes: tuple[tuple[int, int, int, int], ...]) -> Any:
    """機台的正面；`holes` 是轉輪的窗（透明），所以要蓋在轉輪上面。"""
    def make() -> Any:
        from PIL import Image, ImageDraw, ImageFilter
        big, pad, k = _plate(w, h, "#a43a35", "#6d1f22", "#e2b659", 22, 7)
        d = ImageDraw.Draw(big)
        d.rounded_rectangle((pad + 9 * k, pad + 9 * k, pad + (w - 9) * k, pad + (h - 9) * k), 15 * k, outline="#d9a441", width=k)
        shine = Image.new("L", big.size)
        ImageDraw.Draw(shine).rounded_rectangle((pad + 14 * k, pad + 13 * k, pad + (w - 14) * k, pad + h * k * .2), 12 * k, fill=20)
        big.paste((255, 255, 255), (0, 0), Image.composite(shine.filter(ImageFilter.GaussianBlur(6 * k)), Image.new("L", big.size), big.getchannel("A")))
        d = ImageDraw.Draw(big)
        x0, y0 = min(b[0] for b in holes), min(b[1] for b in holes)
        x1, y1 = max(b[2] for b in holes), max(b[3] for b in holes)
        d.rounded_rectangle([pad + v * k for v in (x0 - 14, y0 - 14, x1 + 14, y1 + 14)], 12 * k, fill="#2a1214", outline="#e2b659", width=3 * k)
        for hole in holes:
            box = [pad + v * k for v in hole]
            d.rounded_rectangle(box, 7 * k, fill=(0, 0, 0, 0))
            d.rounded_rectangle(box, 7 * k, outline="#b98631", width=2 * k)
        return _small(big, k)
    return _cached("cabinet", make, w, h, holes)


# ── 五子棋 ────────────────────────────────────────────────────────────

def go_board(side: int, first: float, gap: float, count: int, stars: tuple[int, ...], board: str, line: str) -> tuple[Any, int]:
    """一整塊有厚度的棋盤：木紋、刻進去的格線、星位、桌上的影子。`first` 是第一條線的位置。

    回傳 (圖, 棋盤左上角在圖裡的位置)。很大，由視窗自己留一張。
    """
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    top = cardart.grain(side, side, board, cardart._mix(board, line, .42), 16, 33, .45, .38)
    top = Image.composite(Image.new("RGB", top.size, "#fff0cf"), top, cardart._lamp(side, side, side * .3, side * .22, side * .85, side * .85, .28))
    k = 3
    cut = Image.new("L", (side * k, side * k))                            # 格線
    d = ImageDraw.Draw(cut)
    a, b, thin = first * k, (first + gap * (count - 1)) * k, max(2, round(gap * k * .03))
    for j in range(count):
        at, wide = a + j * gap * k, thin * 2 if j in (0, count - 1) else thin
        d.line((a - wide / 2, at, b + wide / 2, at), fill=235, width=wide)
        d.line((at, a - wide / 2, at, b + wide / 2), fill=235, width=wide)
    r = gap * k * .1
    for sx in stars:
        for sy in stars:
            x, y = a + sx * gap * k, a + sy * gap * k
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    cut = cut.resize((side, side), Image.Resampling.LANCZOS)
    top = Image.composite(Image.new("RGB", top.size, "#ffe9c2"), top, ImageChops.offset(cut, 1, 1).point(_times(.35)))       # 刻痕右下有一點反光
    top = Image.composite(Image.new("RGB", top.size, line), top, cut.point(_times(.85)))
    d = ImageDraw.Draw(top)
    shine = max(1, side // 340)
    d.line((0, 0, side, 0), fill="#fbe3b6", width=shine)
    d.line((0, 0, 0, side), fill="#f3d5a2", width=shine)
    thick, pad = max(4, round(side * .018)), round(side * .11)
    out = Image.new("RGBA", (side + pad * 2, side + thick + pad * 2))
    for off, soft, dark in ((.008, .008, 140), (.03, .03, 140)):
        shade = Image.new("L", (out.width // 2, out.height // 2))
        x = (pad + side * off / 2) / 2
        ImageDraw.Draw(shade).rectangle((x, x + side * off / 4, x + side / 2, x + side * off / 4 + (side + thick) / 2), fill=dark)
        layer = Image.new("RGBA", out.size, (8, 5, 3, 255))
        layer.putalpha(shade.filter(ImageFilter.GaussianBlur(side * soft / 2)).resize(out.size))
        out.alpha_composite(layer)
    out.paste(cardart.grain(side, thick, cardart._mix(board, "#6b4320", .35), cardart._mix(board, "#3c2210", .6), 2, 40), (pad, pad + side))
    out.paste(top, (pad, pad))
    return out, pad


def glass(w: int, h: int) -> Any:
    """深色桌面上淡淡亮起來的一塊，有金邊：輪到誰。"""
    def make() -> Any:
        from PIL import Image, ImageDraw
        k = 3
        big = Image.new("RGBA", (w * k, h * k))
        ImageDraw.Draw(big).rounded_rectangle((k, k, w * k - k, h * k - k), 11 * k, fill=(255, 236, 200, 26), outline=(233, 188, 98, 190), width=round(k * 1.3))
        return _small(big, k)
    return _cached("glass", make, w, h)


def stone(size: int, dark: str, light: str, edge: str, face: str = "", ghost: bool = False) -> Any:
    """棋子：左上打光、下面有影子。`face` 是眼睛的顏色（小蟎棋子）；`ghost` 是滑鼠移過去的預覽。"""
    def make() -> Any:
        from PIL import Image, ImageDraw, ImageFilter
        pad = cardart.pad(size) * _SS
        n = size * _SS
        whole = n + 2 * pad
        big = Image.new("RGBA", (whole, whole))
        if not ghost:
            shadow = Image.new("L", big.size)
            ImageDraw.Draw(shadow).ellipse((pad + n * .03, pad + n * .08, pad + n * 1.03, pad + n * 1.08), fill=130)
            layer = Image.new("RGBA", big.size, (0, 0, 0, 255))
            layer.putalpha(shadow.filter(ImageFilter.GaussianBlur(n * .04)))
            big.alpha_composite(layer)
            shadow = Image.new("L", big.size)                             # 離得遠、比較淡的那一層影子
            ImageDraw.Draw(shadow).ellipse((pad + n * .03, pad + n * .05, pad + n * 1.03, pad + n * 1.05), fill=80)
            layer.putalpha(shadow.reduce(4).filter(ImageFilter.GaussianBlur(n * .008)).resize(big.size))
            big.alpha_composite(layer)
        ball = Image.new("L", big.size)
        ImageDraw.Draw(ball).ellipse((pad, pad, pad + n, pad + n), fill=255)
        lit = Image.new("L", big.size, 255)
        spread = round(n * 1.9)
        lit.paste(Image.radial_gradient("L").resize((spread, spread)), (round(pad + n * .32 - spread / 2), round(pad + n * .26 - spread / 2)))
        body = Image.composite(Image.new("RGB", big.size, cardart._rgb(dark)), Image.new("RGB", big.size, cardart._rgb(light)), lit)
        d = ImageDraw.Draw(body)
        d.ellipse((pad, pad, pad + n, pad + n), outline=cardart._rgb(edge), width=max(1, round(n * .02)))
        if face:
            for x in (.35, .65):
                d.ellipse((pad + n * (x - .06), pad + n * .42, pad + n * (x + .06), pad + n * .58), fill=face)
                blush = x - .16 if x < .5 else x + .04
                d.ellipse((pad + n * blush, pad + n * .6, pad + n * (blush + .13), pad + n * .69), fill="#ff9aa8")
        if ghost:
            ball = ball.point(_times(.45))
        big.paste(body, (0, 0), ball)
        return _small(big)
    return _cached("stone", make, size, dark, light, edge, face, ghost)


# ── 踩地雷 ────────────────────────────────────────────────────────────

def mine_cell(size: int, kind: str, colour: str, ground: str) -> Any:
    """一格（正方形、不透明）。`kind`：shut 還沒翻、lit 滑鼠指到、open 翻開了。"""
    def make() -> Any:
        from PIL import Image, ImageDraw
        k = _SS
        n = size * k
        image = Image.new("RGB", (n, n), cardart._rgb(ground))
        d = ImageDraw.Draw(image)
        if kind == "open":
            d.rounded_rectangle((k * .5, k * .5, n - k * .5, n - k * .5), n * .08, fill=cardart._rgb(colour))
            return _small(image)
        gap, r = n * .04, n * .16
        box = gap, gap, n - gap, n - gap
        light, deep = cardart._mix(colour, "#ffffff", .5 if kind == "lit" else .3), cardart._mix(colour, "#000000", .16)
        d.rounded_rectangle(box, r, fill=cardart._rgb(deep))
        mask = Image.new("L", (n, n))
        ImageDraw.Draw(mask).rounded_rectangle((gap, gap, n - gap, n - gap - n * .07), r, fill=255)       # 下緣露出深色：厚度
        face = cardart._vgrad((n, n), light, cardart._mix(colour, "#ffffff", .18 if kind == "lit" else 0))
        image.paste(face, (0, 0), mask)
        return _small(image)
    return _cached("mine-cell", make, size, kind, colour, ground)


def mine_mark(size: int, kind: str) -> Any:
    """旗子或地雷（透明底）。"""
    def make() -> Any:
        from PIL import Image, ImageDraw
        n = size * _SS
        image = Image.new("RGBA", (n, n))
        d = ImageDraw.Draw(image)
        if kind == "flag":
            d.ellipse((n * .26, n * .74, n * .66, n * .84), fill=(0, 0, 0, 50))
            d.rounded_rectangle((n * .4, n * .18, n * .46, n * .8), n * .03, fill="#4a3a32")
            d.polygon([(n * .46, n * .19), (n * .8, n * .34), (n * .46, n * .5)], fill="#cf3b32")
            d.polygon([(n * .46, n * .19), (n * .8, n * .34), (n * .46, n * .34)], fill="#e8655a")
        else:
            for a in range(8):
                x, y = math.cos(a * math.pi / 4), math.sin(a * math.pi / 4)
                d.line((n * .5 + x * n * .2, n * .5 + y * n * .2, n * .5 + x * n * .36, n * .5 + y * n * .36), fill="#2b3036", width=round(n * .07))
            d.ellipse((n * .24, n * .24, n * .76, n * .76), fill="#2b3036")
            d.ellipse((n * .33, n * .31, n * .49, n * .46), fill="#8b949d")
        return _small(image)
    return _cached("mine-mark", make, size, kind)
