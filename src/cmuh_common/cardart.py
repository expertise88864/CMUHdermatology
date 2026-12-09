# -*- coding: utf-8 -*-
"""牌類遊戲的高畫質牌面與牌桌(使用者 2026-12-09:牌面、桌面要更細緻)。

全部用 Pillow 即時畫(超取樣後縮小 → 抗鋸齒),沒有外部圖檔:
  - 撲克牌:圓角、紙張漸層、牌角索引(上下對稱)、2–10 照傳統點位排花色、A 大花色、J/Q/K 有框的人頭牌
    圖樣(皇冠／后冠／星章,不是任何既有牌組的圖)、牌背格紋。花色用向量畫,不靠字型。
  - 換色接龍(色牌)與麻將:只畫牌身(圓角、厚度、陰影、高光),牌面文字仍由 Tk 疊上去(中文字清楚)。
  - 牌桌:絨布顏色 + 細雜訊紋理 + 中央打光 + 四角壓暗 + 木頭桌緣。

每張圖都帶透明的外框(PAD 像素),放陰影與發亮的金邊;呼叫端把左上角往左上移 PAD。
Pillow 不能用時,呼叫端退回原本的 Tk 畫法(get_* 回傳 None)。
"""
from __future__ import annotations

import logging
import math
import os
from typing import Optional

SS = 4                                   # 超取樣倍數
_FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
_cache: dict = {}
_CACHE_MAX = 600
last_error: Optional[str] = None


def pad(px_w: int) -> int:
    """牌四周留給陰影／金邊的透明邊(像素)。"""
    return max(3, round(px_w * .12))


def _rgb(c: str) -> tuple:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def _mix(c1: str, c2: str, t: float) -> str:
    a, b = _rgb(c1), _rgb(c2)
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b, strict=True))


def _font(size: int, *names: str):
    from PIL import ImageFont
    for n in names:
        p = os.path.join(_FONT_DIR, n)
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default(size)


def _serif(size: int):
    return _font(size, "georgiab.ttf", "timesbd.ttf", "arialbd.ttf", "msjhbd.ttc")


def _remember(key, make):
    global last_error
    if key in _cache:
        return _cache[key]
    try:
        img = make()
    except Exception as e:  # noqa: BLE001 — 畫不出來就退回 Tk 畫法
        last_error = f"{key[0]}: {e!r}"
        logging.debug("[cardart] %s", last_error, exc_info=True)
        return None
    if len(_cache) >= _CACHE_MAX:
        _cache.pop(next(iter(_cache)))
    _cache[key] = img
    return img


# ── 共用的牌身 ─────────────────────────────────────────────────────────
def _vgrad(size: tuple, top: str, bottom: str):
    from PIL import Image
    w, h = size
    a, b = _rgb(top), _rgb(bottom)
    data = bytearray()
    for y in range(h):
        t = y / max(1, h - 1)
        data += bytes(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return Image.frombytes("RGB", (1, h), bytes(data)).resize((w, h))


def _frame(w: int, h: int, glow: bool, lift: float = 1.0):
    """回傳 (大圖 RGBA, 牌身左上角, 縮放倍數):已畫好陰影與(可選的)金色光暈。"""
    from PIL import Image, ImageDraw, ImageFilter
    p = pad(w)
    big = Image.new("RGBA", ((w + 2 * p) * SS, (h + 2 * p) * SS), (0, 0, 0, 0))
    k = SS
    x0, y0 = p * k, p * k
    r = max(2, round(w * .09)) * k
    if glow:
        g = Image.new("L", big.size, 0)
        ImageDraw.Draw(g).rounded_rectangle((x0 - 3 * k, y0 - 3 * k, x0 + w * k + 3 * k, y0 + h * k + 3 * k),
                                            r + 3 * k, fill=255)
        g = g.filter(ImageFilter.GaussianBlur(p * k * .45))
        gold = Image.new("RGBA", big.size, (255, 206, 64, 0))
        gold.putalpha(g)
        big.alpha_composite(gold)
    sh = Image.new("L", big.size, 0)
    off = round(max(1, w * .03) * lift * k)
    ImageDraw.Draw(sh).rounded_rectangle((x0 + off * .4, y0 + off, x0 + w * k + off * .4, y0 + h * k + off), r,
                                         fill=110)
    sh = sh.filter(ImageFilter.GaussianBlur(max(1, w * .04) * k))
    shadow = Image.new("RGBA", big.size, (0, 0, 0, 0))
    shadow.putalpha(sh)
    big.alpha_composite(shadow)
    return big, (x0, y0), r


def _body(big, x0, y0, w, h, r, fill, *, top: Optional[str] = None, border: str = "#9e9a90", glow=False):
    """圓角牌身:垂直漸層填色 + 細邊框。"""
    from PIL import Image, ImageDraw
    k = SS
    m = Image.new("L", big.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((x0, y0, x0 + w * k, y0 + h * k), r, fill=255)
    grad = _vgrad((w * k, h * k), top or fill, fill)
    layer = Image.new("RGBA", big.size, (0, 0, 0, 0))
    layer.paste(grad, (x0, y0))
    layer.putalpha(m)
    big.alpha_composite(layer)
    d = ImageDraw.Draw(big)
    d.rounded_rectangle((x0, y0, x0 + w * k, y0 + h * k), r, outline=_rgb("#f2b705" if glow else border),
                        width=max(1, round((2.2 if glow else .9) * k * max(1, w / 60))))
    return d


def _finish(big, w, h):
    from PIL import Image
    p = pad(w)
    return big.resize((w + 2 * p, h + 2 * p), Image.Resampling.LANCZOS)


# ── 花色(向量) ───────────────────────────────────────────────────────
def suit_shape(d, suit: int, cx: float, cy: float, size: float, fill) -> None:
    """在 (cx, cy) 畫一個高約 size 的花色。0 ♣ 1 ♦ 2 ♥ 3 ♠。"""
    s = size / 2
    if suit == 1:                                         # 方塊
        d.polygon([(cx, cy - s), (cx + s * .72, cy), (cx, cy + s), (cx - s * .72, cy)], fill=fill)
    elif suit == 2:                                       # 紅心
        r = s * .52
        d.ellipse((cx - 2 * r + r * .08, cy - s * .62 - r * .1, cx + r * .08, cy - s * .62 + 2 * r - r * .1), fill=fill)
        d.ellipse((cx - r * .08, cy - s * .62 - r * .1, cx + 2 * r - r * .08, cy - s * .62 + 2 * r - r * .1), fill=fill)
        d.polygon([(cx - s * .98, cy - s * .12), (cx + s * .98, cy - s * .12), (cx, cy + s)], fill=fill)
    elif suit == 3:                                       # 黑桃:倒過來的心 + 柄
        r = s * .5
        d.ellipse((cx - 2 * r + r * .1, cy - r * .2, cx + r * .1, cy + 2 * r - r * .2), fill=fill)
        d.ellipse((cx - r * .1, cy - r * .2, cx + 2 * r - r * .1, cy + 2 * r - r * .2), fill=fill)
        d.polygon([(cx - s * .95, cy + s * .32), (cx + s * .95, cy + s * .32), (cx, cy - s)], fill=fill)
        d.polygon([(cx, cy + s * .2), (cx + s * .38, cy + s), (cx - s * .38, cy + s)], fill=fill)
    else:                                                 # 梅花:三個圓 + 柄
        r = s * .36
        for dx, dy in ((0, -s * .52), (-s * .5, s * .08), (s * .5, s * .08)):
            d.ellipse((cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r), fill=fill)
        d.polygon([(cx, cy - s * .1), (cx + s * .34, cy + s), (cx - s * .34, cy + s)], fill=fill)
        d.ellipse((cx - r * .5, cy - r * .3, cx + r * .5, cy + r * .7), fill=fill)


# 2–10 的傳統點位(x: 0 左、.5 中、1 右;y: 0 上、1 下;flip=True 表示倒著畫)
PIPS = {
    2: [(.5, 0), (.5, 1)],
    3: [(.5, 0), (.5, .5), (.5, 1)],
    4: [(0, 0), (1, 0), (0, 1), (1, 1)],
    5: [(0, 0), (1, 0), (.5, .5), (0, 1), (1, 1)],
    6: [(0, 0), (1, 0), (0, .5), (1, .5), (0, 1), (1, 1)],
    7: [(0, 0), (1, 0), (.5, .25), (0, .5), (1, .5), (0, 1), (1, 1)],
    8: [(0, 0), (1, 0), (.5, .25), (0, .5), (1, .5), (.5, .75), (0, 1), (1, 1)],
    9: [(0, 0), (1, 0), (0, 1 / 3), (1, 1 / 3), (.5, .5), (0, 2 / 3), (1, 2 / 3), (0, 1), (1, 1)],
    10: [(0, 0), (1, 0), (.5, 1 / 6), (0, 1 / 3), (1, 1 / 3), (0, 2 / 3), (1, 2 / 3), (.5, 5 / 6), (0, 1), (1, 1)],
}
RANK_TEXT = {1: "A", 11: "J", 12: "Q", 13: "K"}
RED, BLACK = "#c8102e", "#1b1b22"


def _pip(big, suit, cx, cy, size, color, flip) -> None:
    """一個花色;下半部的點倒著畫(跟真的撲克牌一樣)。"""
    from PIL import Image, ImageDraw
    if not flip:
        suit_shape(ImageDraw.Draw(big), suit, cx, cy, size, color)
        return
    n = int(size * 1.4) + 4
    tile = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    suit_shape(ImageDraw.Draw(tile), suit, n / 2, n / 2, size, color)
    tile = tile.rotate(180)
    big.alpha_composite(tile, (int(cx - n / 2), int(cy - n / 2)))


def _index(big, rank, suit, x0, y0, w, h, color) -> None:
    """牌角索引:左上一組,右下再一組(轉 180 度)。"""
    from PIL import Image, ImageDraw
    k = SS
    text = RANK_TEXT.get(rank, str(rank))
    fs = round(h * k * (.15 if text != "10" else .13))
    corner = Image.new("RGBA", (round(w * k * .24), round(h * k * .3)), (0, 0, 0, 0))
    d = ImageDraw.Draw(corner)
    f = _serif(fs)
    cx = corner.width / 2
    d.text((cx, 0), text, font=f, fill=color, anchor="mt")
    suit_shape(d, suit, cx, fs * 1.32, fs * .78, color)
    big.alpha_composite(corner, (round(x0 + w * k * .015), round(y0 + h * k * .035)))
    rot = corner.rotate(180)
    big.alpha_composite(rot, (round(x0 + w * k - rot.width - w * k * .015),
                              round(y0 + h * k - rot.height - h * k * .035)))


def _court(big, rank, suit, x0, y0, w, h, color) -> None:
    """J/Q/K:內框 + 底色漸層 + 冠飾 + 大字母 + 四角小花色。原創的簡化圖樣。"""
    from PIL import ImageDraw
    k = SS
    fx0, fy0 = x0 + w * k * .2, y0 + h * k * .16
    fx1, fy1 = x0 + w * k * .8, y0 + h * k * .84
    tint = ("#fbe3b0", "#f3c77a") if rank == 13 else (("#f9d3d8", "#eba5b2") if rank == 12 else ("#d6e4f7", "#a9c3ea"))
    grad = _vgrad((int(fx1 - fx0), int(fy1 - fy0)), tint[0], tint[1])
    big.paste(grad, (int(fx0), int(fy0)))
    d = ImageDraw.Draw(big)
    lw = max(1, round(w * k * .015))
    d.rectangle((fx0, fy0, fx1, fy1), outline=_rgb(color), width=lw)
    d.rectangle((fx0 + lw * 2.5, fy0 + lw * 2.5, fx1 - lw * 2.5, fy1 - lw * 2.5), outline=_rgb("#b8902c"),
                width=max(1, lw // 2))
    cx, fw = (fx0 + fx1) / 2, fx1 - fx0
    gold, dark = _rgb("#d4a017"), _rgb("#8a6508")
    top = fy0 + (fy1 - fy0) * .12
    if rank == 13:                                        # 皇冠
        base = top + fw * .32
        d.polygon([(cx - fw * .32, base), (cx - fw * .34, top + fw * .06), (cx - fw * .16, top + fw * .2),
                   (cx, top), (cx + fw * .16, top + fw * .2), (cx + fw * .34, top + fw * .06), (cx + fw * .32, base)],
                  fill=gold, outline=dark)
        for dx in (-.34, 0, .34):
            r = fw * .045
            d.ellipse((cx + fw * dx - r, top + (0 if dx == 0 else fw * .06) - r, cx + fw * dx + r,
                       top + (0 if dx == 0 else fw * .06) + r), fill=_rgb("#e53935"))
    elif rank == 12:                                      # 后冠:弧形 + 珍珠
        d.chord((cx - fw * .3, top, cx + fw * .3, top + fw * .5), 180, 360, fill=gold, outline=dark)
        for j in range(5):
            a = math.pi * (j + .5) / 5
            px, py = cx - math.cos(a) * fw * .3, top + fw * .25 - math.sin(a) * fw * .25
            r = fw * .04
            d.ellipse((px - r, py - r, px + r, py + r), fill=(255, 250, 240), outline=dark)
    else:                                                 # 星章
        pts = []
        for j in range(10):
            a = -math.pi / 2 + math.pi * j / 5
            rr = fw * (.2 if j % 2 == 0 else .085)
            pts.append((cx + math.cos(a) * rr, top + fw * .2 + math.sin(a) * rr))
        d.polygon(pts, fill=gold, outline=dark)
    letter = RANK_TEXT[rank]
    d.text((cx, (fy0 + fy1) / 2 + (fy1 - fy0) * .12), letter, font=_serif(round((fy1 - fy0) * .46)), fill=color,
           anchor="mm")
    s = fw * .16
    for px, py, flip in ((fx0 + s * .9, fy0 + s * 1.0, False), (fx1 - s * .9, fy1 - s * 1.0, True)):
        _pip(big, suit, px, py, s, color, flip)


def _poker_face(rank: int, suit: int, w: int, h: int, glow: bool):
    from PIL import ImageDraw
    big, (x0, y0), r = _frame(w, h, glow)
    _body(big, x0, y0, w, h, r, "#fbf7ee", top="#ffffff", glow=glow)
    color = RED if suit in (1, 2) else BLACK
    k = SS
    if w >= 34:
        _index(big, rank, suit, x0, y0, w, h, color)
    else:                                                  # 很小的牌:數字與花色都擠在上面 4 成
        d = ImageDraw.Draw(big)                            # (橋牌夢家直排時只露出上緣,外審第 1 輪)
        d.text((x0 + w * k / 2, y0 + h * k * .03), RANK_TEXT.get(rank, str(rank)), font=_serif(round(h * k * .24)),
               fill=color, anchor="mt")
        suit_shape(d, suit, x0 + w * k / 2, y0 + h * k * .35, h * k * .15, color)
        suit_shape(d, suit, x0 + w * k / 2, y0 + h * k * .7, h * k * .3, color)
        return _finish(big, w, h)
    if rank == 1:
        size = w * k * (.58 if suit == 3 else .46)
        suit_shape(ImageDraw.Draw(big), suit, x0 + w * k / 2, y0 + h * k / 2, size, color)
        if suit == 3:                                     # 黑桃 A 的細金框
            d = ImageDraw.Draw(big)
            rr = size * .75
            d.ellipse((x0 + w * k / 2 - rr, y0 + h * k / 2 - rr, x0 + w * k / 2 + rr, y0 + h * k / 2 + rr),
                      outline=_rgb("#c9a227"), width=max(1, round(k * w / 80)))
    elif rank >= 11:
        _court(big, rank, suit, x0, y0, w, h, color)
    else:
        ax0, ax1 = x0 + w * k * .34, x0 + w * k * .66
        ay0, ay1 = y0 + h * k * .2, y0 + h * k * .8
        size = w * k * (.19 if rank <= 8 else .17)
        for px, py in PIPS[rank]:
            _pip(big, suit, ax0 + (ax1 - ax0) * px, ay0 + (ay1 - ay0) * py, size, color, py > .55)
    return _finish(big, w, h)


def _poker_back(w: int, h: int, glow: bool, color: str = "#22427a"):
    from PIL import ImageDraw
    big, (x0, y0), r = _frame(w, h, glow)
    _body(big, x0, y0, w, h, r, "#fdfdfd", border="#8a8a8a", glow=glow)
    k = SS
    m = max(2, round(w * .07)) * k
    ix0, iy0, ix1, iy1 = x0 + m, y0 + m, x0 + w * k - m, y0 + h * k - m
    d = ImageDraw.Draw(big)
    d.rounded_rectangle((ix0, iy0, ix1, iy1), max(1, r // 2), fill=_rgb(color))
    from PIL import Image
    step = max(4, round(w * .12)) * k
    line = _rgb(_mix(color, "#ffffff", .32))
    lw = max(1, round(k * .7))
    pw, ph = int(ix1 - ix0), int(iy1 - iy0)
    pat = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))          # 斜格紋畫在內框大小的圖上,不會超出去
    pd = ImageDraw.Draw(pat)
    for xx in range(-ph, pw, step):
        pd.line((xx, 0, xx + ph, ph), fill=line, width=lw)
        pd.line((xx + ph, 0, xx, ph), fill=line, width=lw)
    big.alpha_composite(pat, (int(ix0), int(iy0)))
    d.rounded_rectangle((ix0, iy0, ix1, iy1), max(1, r // 2), outline=_rgb("#ffffff"), width=max(1, round(k * 1.2)))
    cx, cy, rr = (ix0 + ix1) / 2, (iy0 + iy1) / 2, (ix1 - ix0) * .22
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=_rgb(_mix(color, "#000000", .25)), outline=_rgb("#e8c25a"),
              width=max(1, round(k * 1.2)))
    suit_shape(d, 2, cx, cy, rr * 1.0, _rgb("#e8c25a"))
    return _finish(big, w, h)


def poker(rank: Optional[int], suit: Optional[int], w: int, h: int, *, up: bool = True, glow: bool = False):
    """撲克牌 → PIL RGBA(含 PAD 透明邊)。up=False 或 rank=None 是牌背。"""
    w, h = max(8, int(w)), max(10, int(h))
    if not up or rank is None or suit is None:
        return _remember(("back", w, h, glow), lambda: _poker_back(w, h, glow))
    return _remember(("poker", rank, suit, w, h, glow), lambda: _poker_face(rank, suit, w, h, glow))


# ── 換色接龍(色牌)牌身 ────────────────────────────────────────────────
def _color_card(color: Optional[str], wild: bool, back: bool, w: int, h: int, glow: bool, quad: tuple):
    from PIL import Image, ImageDraw
    big, (x0, y0), r = _frame(w, h, glow)
    k = SS
    _body(big, x0, y0, w, h, r, "#ffffff", border="#c8c8c8", glow=glow)
    m = max(2, round(w * .06)) * k
    inner = (x0 + m, y0 + m, x0 + w * k - m, y0 + h * k - m)
    base = "#26262b" if (wild or back) else (color or "#888888")
    grad = _vgrad((int(inner[2] - inner[0]), int(inner[3] - inner[1])), _mix(base, "#ffffff", .18),
                  _mix(base, "#000000", .12))
    mask = Image.new("L", grad.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, grad.width - 1, grad.height - 1), max(1, r // 2), fill=255)
    layer = grad.convert("RGBA")
    layer.putalpha(mask)
    big.alpha_composite(layer, (int(inner[0]), int(inner[1])))
    # 中間斜的白色橢圓(畫在小圖上再轉)
    ew, eh = int((inner[2] - inner[0]) * .74), int((inner[3] - inner[1]) * .9)
    ell = Image.new("RGBA", (int(eh * 1.1), int(eh * 1.1)), (0, 0, 0, 0))
    ed = ImageDraw.Draw(ell)
    box = ((ell.width - ew) / 2, (ell.height - eh) / 2, (ell.width + ew) / 2, (ell.height + eh) / 2)
    if wild:
        for j, col in enumerate(quad):
            ed.pieslice(box, 90 * j - 90, 90 * j, fill=_rgb(col))
    elif back:
        ed.ellipse(box, fill=_rgb("#e53935"))
    else:
        ed.ellipse(box, fill=(255, 255, 255))
    ell = ell.rotate(-28, resample=Image.Resampling.BICUBIC)
    big.alpha_composite(ell, (int((inner[0] + inner[2]) / 2 - ell.width / 2), int((inner[1] + inner[3]) / 2 - ell.height / 2)))
    # 左上的光澤
    gl = Image.new("L", big.size, 0)
    ImageDraw.Draw(gl).polygon([(inner[0], inner[1]), (inner[0] + (inner[2] - inner[0]) * .55, inner[1]),
                                (inner[0], inner[1] + (inner[3] - inner[1]) * .35)], fill=46)
    shine = Image.new("RGBA", big.size, (255, 255, 255, 0))
    shine.putalpha(gl)
    big.alpha_composite(shine)
    return _finish(big, w, h)


def color_card(color: Optional[str], w: int, h: int, *, wild: bool = False, back: bool = False, glow: bool = False,
               quad: tuple = ("#e53935", "#fbc02d", "#43a047", "#1e88e5")):
    w, h = max(8, int(w)), max(10, int(h))
    return _remember(("cc", color, wild, back, w, h, glow, quad),
                     lambda: _color_card(color, wild, back, w, h, glow, quad))


# ── 麻將牌身 ─────────────────────────────────────────────────────────
def _tile(w: int, h: int, back: bool, glow: bool):
    from PIL import ImageDraw
    big, (x0, y0), r = _frame(w, h, glow, lift=.7)
    k = SS
    thick = max(2, round(h * .1)) * k                    # 牌的厚度:下緣露出綠色背板
    d = ImageDraw.Draw(big)
    d.rounded_rectangle((x0, y0 + thick * .4, x0 + w * k, y0 + h * k), r, fill=_rgb("#1f7a5c"))
    d.rounded_rectangle((x0, y0 + thick * .4, x0 + w * k, y0 + h * k), r, outline=_rgb("#155743"),
                        width=max(1, round(k * .8)))
    face_h = (h * k - thick) / k
    if back:
        _body(big, x0, y0, w, int(face_h), r, "#2a8f6c", top="#47b08a", border="#155743", glow=glow)
    else:
        _body(big, x0, y0, w, int(face_h), r, "#f4ecd6", top="#fffdf5", border="#b9ae8f", glow=glow)
        d = ImageDraw.Draw(big)                         # 牌面左上的光
        d.line((x0 + r, y0 + k * 1.5, x0 + w * k * .6, y0 + k * 1.5), fill=(255, 255, 255), width=max(1, k))
    return _finish(big, w, h)


def tile(w: int, h: int, *, back: bool = False, glow: bool = False):
    """麻將牌身(文字由呼叫端疊上去)。牌面在上方 (1 - 0.1) 的高度裡。"""
    w, h = max(8, int(w)), max(10, int(h))
    return _remember(("tile", w, h, back, glow), lambda: _tile(w, h, back, glow))


# ── 牌桌 ─────────────────────────────────────────────────────────────
def _felt(w: int, h: int, color: str, rim: bool):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    import random
    base = Image.new("RGB", (w, h), _rgb(color))
    rnd = random.Random(7)                               # 固定的絨布紋理
    noise = Image.frombytes("L", (max(1, w // 2), max(1, h // 2)),
                            bytes(rnd.randrange(108, 148) for _ in range(max(1, w // 2) * max(1, h // 2))))
    noise = noise.resize((w, h), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(.6))
    tex = Image.merge("RGB", (noise, noise, noise))
    base = ImageChops.overlay(base, tex)
    light = Image.new("L", (w, h), 0)                    # 中央打光
    ImageDraw.Draw(light).ellipse((w * .12, h * .05, w * .88, h * .95), fill=255)
    light = light.filter(ImageFilter.GaussianBlur(min(w, h) * .18))
    bright = Image.new("RGB", (w, h), _rgb(_mix(color, "#ffffff", .2)))
    base = Image.composite(bright, base, light.point(lambda v: int(v * .55)))
    dark = Image.new("L", (w, h), 255)                   # 四角壓暗
    ImageDraw.Draw(dark).ellipse((-w * .2, -h * .3, w * 1.2, h * 1.3), fill=0)
    dark = dark.filter(ImageFilter.GaussianBlur(min(w, h) * .12))
    base = Image.composite(Image.new("RGB", (w, h), (6, 14, 10)), base, dark.point(lambda v: int(v * .55)))
    if rim:                                              # 木頭桌緣
        b = max(6, round(min(w, h) * .022))
        d = ImageDraw.Draw(base)
        for j in range(b):
            t = j / max(1, b - 1)
            col = _rgb(_mix("#3e2414", "#8a5a33", math.sin(t * math.pi)))
            d.rectangle((j, j, w - 1 - j, h - 1 - j), outline=col)
        d.rectangle((b, b, w - 1 - b, h - 1 - b), outline=_rgb("#c9a227"))
        inner = Image.new("L", (w, h), 0)               # 桌緣在絨布上的影子
        ImageDraw.Draw(inner).rectangle((b, b, w - 1 - b, h - 1 - b), outline=255, width=max(2, b // 2))
        inner = inner.filter(ImageFilter.GaussianBlur(b * .6))
        base = Image.composite(Image.new("RGB", (w, h), (0, 0, 0)), base, inner.point(lambda v: int(v * .5)))
    return base


def felt(w: int, h: int, color: str = "#1f5f3f", *, rim: bool = True):
    """牌桌背景(RGB),大小 w×h 像素。不進共用快取(每種視窗大小一張會吃掉大量記憶體,外審第 1 輪);
    視窗自己只留目前這一張(draw_felt)。"""
    global last_error
    w, h = max(2, int(w)), max(2, int(h))
    try:
        return _felt(w, h, color, rim)
    except Exception as e:  # noqa: BLE001
        last_error = f"felt: {e!r}"
        return None


class PhotoCache:
    """PIL 圖 → Tk PhotoImage(同一張圖只轉一次,並且留著參照免得被回收)。"""

    LIMIT = 800

    def __init__(self, master) -> None:
        self.master = master
        self._photos: dict = {}                 # id(圖) → (圖, PhotoImage, 最後用到的那一幀)
        self.frame = 0

    def new_frame(self) -> None:
        """每次重畫開始時呼叫;清快取時只清掉這一幀沒用到的(用到的還掛在畫布上,外審第 1 輪)。"""
        self.frame += 1

    def get(self, img):
        if img is None:
            return None
        key = id(img)
        hit = self._photos.get(key)
        if hit is not None and hit[0] is img:
            self._photos[key] = (img, hit[1], self.frame)
            return hit[1]
        try:
            from PIL import ImageTk
            photo = ImageTk.PhotoImage(img, master=self.master)
        except Exception as e:  # noqa: BLE001
            global last_error
            last_error = f"ImageTk: {e!r}"
            return None
        if len(self._photos) >= self.LIMIT:
            self._photos = {k: v for k, v in self._photos.items() if v[2] == self.frame}
        self._photos[key] = (img, photo, self.frame)
        return photo


# ── 給遊戲視窗用(視窗要有 cv、s、ox、oy;先用基準座標畫,最後整體 scale + move) ──
def _photos(win) -> PhotoCache:
    pc = getattr(win, "_card_photos", None)
    if pc is None:
        pc = PhotoCache(win.cv)
        win._card_photos = pc
    return pc


def draw_image(win, x: float, y: float, img, wpx: int) -> bool:
    """把帶 PAD 透明邊的牌圖貼在基準座標 (x, y)(牌身左上角)。失敗回 False,呼叫端改用 Tk 畫。"""
    if img is None:
        return False
    photo = _photos(win).get(img)
    if photo is None:
        return False
    p = (img.width - wpx) / 2
    win.cv.create_image(x - p / win.s, y - p / win.s, image=photo, anchor="nw")
    return True


def draw_felt(win, cw: int, ch: int, color: str, *, rim: bool = True) -> bool:
    """整張畫布鋪上牌桌(cw×ch 是畫布的實際像素)。每次重畫一開始呼叫,順便標記新的一幀。"""
    _photos(win).new_frame()
    key = (int(cw), int(ch), color, rim)
    cur = getattr(win, "_felt", None)
    if cur is None or cur[0] != key:                    # 只留目前大小的這一張;換大小就放掉舊的
        win._felt = None
        img = felt(cw, ch, color, rim=rim)
        if img is None:
            return False
        try:
            from PIL import ImageTk
            photo = ImageTk.PhotoImage(img, master=win.cv)
        except Exception as e:  # noqa: BLE001
            global last_error
            last_error = f"ImageTk: {e!r}"
            return False
        win._felt = cur = (key, photo)
    photo = cur[1]
    win.cv.create_image(-win.ox / win.s, -win.oy / win.s, image=photo, anchor="nw")
    return True


def px(win, base: float) -> int:
    """基準長度 → 實際像素(牌的大小)。"""
    return max(1, round(base * win.s))
