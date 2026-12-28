"""牌面上的小蟎：撲克牌的 J、Q、K，和換色接龍整副牌（使用者 2026-12-26：更細緻、更有質感）。

撲克牌：J 是戴學士帽穿白袍的、Q 戴蝴蝶結、K 戴皇冠；四種花色是四個品種，上下對稱，和真的撲克牌一樣。
換色接龍：四種顏色是四個品種，數字牌的小蟎從下面探頭，「禁」在睡覺、「轉」是兩個箭頭、「換色」是四色風車。
都是自己畫的圖，不是任何既有牌組的圖。畫在 `cardart` 放大 `SS` 倍的底圖上，座標由它給。
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

SUIT_MITES = ("matcha", "sunny", "strawberry", "night")          # ♣ ♦ ♥ ♠
COLOUR_MITES = ("strawberry", "sunny", "matcha", "night")        # 紅 黃 綠 藍
SUIT_GROUND = (("#eef6e4", "#cfe3b8"), ("#fff7dc", "#f8e2a0"), ("#fdeaee", "#f6c6d0"), ("#e9edfa", "#c3cdee"))
_DRESS = {11: ("grad", "coat", "normal"), 12: ("bow", "hoodie", "happy"), 13: ("crown", "tang", "normal")}
_BUST = 21                                                        # 露出幾格寬（頭在右邊）
_PAPER, _INK = "#fffaf0", "#2b2430"


@lru_cache(maxsize=64)
def bust(variety: str, mood: str = "normal", hat: str = "", cloth: str = "", legs: int = 3) -> Any:
    """小蟎的上半身，每格 1 點；`legs` 是下面切掉幾列。"""
    from .desk_pet import catalog, nest, sprites
    image = nest.cells(sprites.Look(catalog.ADULT, variety, mood, hat=hat, cloth=cloth))
    return image.crop((image.width - _BUST, 0, image.width, image.height - legs))


def _big(image: Any, wide: float) -> Any:
    """放大到大約 `wide` 寬，一格一格清楚。"""
    from PIL import Image
    k = max(1, round(wide / image.width))
    return image.resize((image.width * k, image.height * k), Image.Resampling.NEAREST)


def court(rank: int, suit: int, w: int, h: int, colour: str) -> Any:
    """J、Q、K 中間那一塊圖（w×h）：上半一隻，下半轉 180 度。"""
    from PIL import Image, ImageDraw

    from . import cardart
    half = h // 2
    top, bottom = SUIT_GROUND[suit]
    part = cardart._vgrad((w, half), top, bottom).convert("RGBA")
    draw = ImageDraw.Draw(part)
    line = max(1, round(w * .012))
    for n in range(1, 8):                                                         # 背後淡淡的光芒
        angle = math.pi * n / 8
        draw.line((w / 2, half * .72, w / 2 + math.cos(angle) * w, half * .72 - math.sin(angle) * w), fill=cardart._mix(bottom, "#ffffff", .45), width=line * 2)
    hat, cloth, mood = _DRESS[rank]
    mite = bust(SUIT_MITES[suit], mood, hat, cloth)
    k = max(1, int(half * .95 / mite.height))
    mite = mite.resize((mite.width * k, mite.height * k), Image.Resampling.NEAREST)
    left = round(w * .97) - mite.width                                            # 身體從左邊出去，像半身像
    part.alpha_composite(mite.crop((max(0, -left), 0, mite.width, mite.height)), (max(0, left), half - mite.height))
    out = Image.new("RGBA", (w, half * 2))
    out.alpha_composite(part)
    out.alpha_composite(part.rotate(180), (0, half))
    draw = ImageDraw.Draw(out)
    band = max(2, round(h * .012))
    draw.rectangle((0, half - band, w, half + band), fill="#d9b04a")
    draw.line((0, half, w, half), fill=colour, width=max(1, band // 2))
    draw.rectangle((0, 0, w - 1, half * 2 - 1), outline="#c79a35", width=max(1, round(w * .02)))
    return out


# ── 換色接龍 ──────────────────────────────────────────────────────────

def sign(face: str, size: int, ink: str, quad: tuple[str, ...]) -> Any:
    """牌的數字或符號，size 高的方圖。"""
    from PIL import Image, ImageDraw

    from . import cardart
    out = Image.new("RGBA", (round(size * 1.5), size))
    draw, x, y = ImageDraw.Draw(out), out.width / 2, size / 2
    r, thick = size * .4, max(1, round(size * .13))
    if face == "禁":
        draw.ellipse((x - r, y - r, x + r, y + r), outline=ink, width=thick)
        d = (r - thick / 2) * .72
        draw.line((x - d, y + d, x + d, y - d), fill=ink, width=thick)
    elif face == "轉":
        for side in (1, -1):                                                      # 一上一下兩個箭頭
            row = y - side * size * .19
            tip, tail = x + side * r * 1.05, x - side * r * 1.05
            draw.line((tail, row, tip - side * r * .5, row), fill=ink, width=thick)
            draw.polygon([(tip, row), (tip - side * r * .7, row - r * .48), (tip - side * r * .7, row + r * .48)], fill=ink)
    elif face == "換色":
        for n, colour in enumerate(quad):
            draw.pieslice((x - r * 1.1, y - r * 1.1, x + r * 1.1, y + r * 1.1), 90 * n - 90, 90 * n, fill=colour, outline="#ffffff", width=max(1, thick // 4))
        draw.ellipse((x - r * .3, y - r * .3, x + r * .3, y + r * .3), fill="#ffffff")
    else:
        draw.text((x, y), face, font=cardart._font(round(size * (1.12 if len(face) == 1 else .92)), "segoeuib.ttf", "arialbd.ttf", "msjhbd.ttc"), fill=ink, anchor="mm")
    return out


def colour_face(colour: int, face: str, w: int, h: int, r: int, quad: tuple[str, ...]) -> Any:
    """換色接龍的一張牌（不含外框和陰影）。`colour` 是 0～3；換色牌是 -1。"""
    from PIL import Image, ImageDraw

    from . import cardart
    wild = colour < 0
    ground = "#34303c" if wild else quad[colour]
    out = cardart._vgrad((w, h), cardart._mix(ground, "#ffffff", .16), cardart._mix(ground, "#000000", .1)).convert("RGBA")
    draw = ImageDraw.Draw(out)
    x0, y0, x1, y1 = round(w * .11), round(h * .175), round(w * .89), round(h * .825)
    window = Image.new("L", (w, h))
    ImageDraw.Draw(window).rounded_rectangle((x0, y0, x1, y1), r, fill=255)
    inner = cardart._vgrad((w, h), "#ffffff", _PAPER if wild else cardart._mix(ground, "#ffffff", .78)).convert("RGBA")
    ink = _INK if wild else cardart._mix(ground, "#000000", .34 if colour != 1 else .48)
    big = sign("換色" if face == "換色+4" else face, round(h * (.23 if face == "換色+4" else .29)), ink, quad)
    mood = "sleep" if face == "禁" else "wow" if face.startswith("+") or face.endswith("+4") else "happy"
    if face == "換色+4":
        inner.alpha_composite(big, ((w - big.width) // 2, round(h * .165)))
        more = sign("+4", round(h * .19), ink, quad)
        inner.alpha_composite(more, ((w - more.width) // 2, round(h * .375)))
    else:
        inner.alpha_composite(big, ((w - big.width) // 2, round(h * .195)))
    mite = _big(bust("cream" if wild else COLOUR_MITES[colour], mood, legs=4), (x1 - x0) * (.62 if face == "換色+4" else .78))
    at = y1 - round(mite.height * (.86 if face == "換色+4" else 1))
    if not wild:                                                                   # 頭上有葉子、光芒的低一點，不碰到數字
        at = max(at, round(h * .195) + big.height)
    inner.alpha_composite(mite, ((w - mite.width) // 2, at))
    out.paste(inner, (0, 0), window)
    draw.rounded_rectangle((x0, y0, x1, y1), r, outline=cardart._mix(ground, "#000000", .22), width=max(1, round(w * .012)))
    corner = sign("+4" if face == "換色+4" else face, round(h * .14), "#ffffff", quad)
    corner = corner.crop(corner.getbbox() or (0, 0, 1, 1))
    side, high = round(w * .15), round(h * .09)                                    # 牌角：中心放在同一個位置
    spot = side - corner.width // 2, high - corner.height // 2
    out.alpha_composite(corner, (max(round(w * .05), spot[0]), spot[1]))
    out.alpha_composite(corner.rotate(180), (min(w - corner.width - round(w * .05), w - spot[0] - corner.width), h - spot[1] - corner.height))
    return out


def colour_back(w: int, h: int, r: int) -> Any:
    """牌背：深藍底、斜格，中間一顆蛋。"""
    from PIL import Image, ImageDraw

    from . import cardart
    from .desk_pet import nest, sprites
    out = cardart._vgrad((w, h), "#46527a", "#2c3558").convert("RGBA")
    draw, step = ImageDraw.Draw(out), max(6, round(w * .17))
    for x in range(-h, w, step):
        draw.line((x, 0, x + h, h), fill="#54618c", width=max(1, round(w * .012)))
        draw.line((x + h, 0, x, h), fill="#54618c", width=max(1, round(w * .012)))
    m = round(w * .07)
    draw.rounded_rectangle((m, m, w - m, h - m), r, outline="#d8c79a", width=max(1, round(w * .018)))
    rr, x, y = w * .3, w / 2, h / 2
    draw.ellipse((x - rr, y - rr, x + rr, y + rr), fill="#f3ead2", outline="#d8c79a", width=max(1, round(w * .02)))
    egg = _big(nest.cells(sprites.Look(0, "cream", "sleep")), rr * 1.15)
    out.alpha_composite(egg, (round(x - egg.width / 2), round(y - egg.height / 2)))
    mask = Image.new("L", (w, h), 255)
    out.putalpha(mask)
    return out
