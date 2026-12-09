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
def _tile(w: int, h: int, back: bool, glow: bool, t: Optional[int] = None):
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
        if t is not None:
            _mj_face(big, t, x0, y0, w * k, face_h * k)
    return _finish(big, w, h)


def tile(w: int, h: int, *, back: bool = False, glow: bool = False):
    """麻將牌身(空白牌面)。牌面在上方 (1 - 0.1) 的高度裡。"""
    w, h = max(8, int(w)), max(10, int(h))
    return _remember(("tile", w, h, back, glow), lambda: _tile(w, h, back, glow))


def mahjong(t: int, w: int, h: int, *, glow: bool = False):
    """完整的麻將牌(牌身 + 牌面圖案):萬子、筒子、條子、字牌、花牌。t 的編碼同 tablegames.mahjong。"""
    w, h = max(8, int(w)), max(10, int(h))
    if (t < 9 or t >= 27) and t != 33 and not has_cjk_font():   # 要寫字的牌沒有字型:直接退回 Tk 文字
        return None
    return _remember(("mj", t, w, h, glow), lambda: _tile(w, h, False, glow, t))


# ── 麻將牌面 ─────────────────────────────────────────────────────────
MJ_RED, MJ_GREEN, MJ_BLUE, MJ_INK = "#c0262d", "#13804a", "#1d4f9c", "#1d2433"
NUM_CN = ("一", "二", "三", "四", "五", "六", "七", "八", "九")
HONORS = ("東", "南", "西", "北", "中", "發", "白")
FLOWERS = ("春", "夏", "秋", "冬", "梅", "蘭", "竹", "菊")
_G, _B, _R = MJ_GREEN, MJ_BLUE, MJ_RED
# 筒子:圓的位置(牌面 0..1 座標)與顏色
DOTS = {
    2: [(.5, .27, _G), (.5, .73, _B)],
    3: [(.24, .2, _B), (.5, .5, _R), (.76, .8, _G)],
    4: [(.28, .27, _B), (.72, .27, _G), (.28, .73, _G), (.72, .73, _B)],
    5: [(.26, .22, _B), (.74, .22, _G), (.5, .5, _R), (.26, .78, _G), (.74, .78, _B)],
    6: [(.3, .17, _G), (.7, .17, _G), (.3, .52, _R), (.7, .52, _R), (.3, .83, _R), (.7, .83, _R)],
    7: [(.2, .12, _G), (.5, .24, _G), (.8, .36, _G), (.3, .62, _R), (.7, .62, _R), (.3, .87, _R), (.7, .87, _R)],
    8: [(.3, y, _B) for y in (.12, .37, .63, .88)] + [(.7, y, _B) for y in (.12, .37, .63, .88)],
    9: [(x, y, c) for y, c in ((.17, _B), (.5, _R), (.83, _G)) for x in (.2, .5, .8)],
}
# 條子:每根竹子的中心與顏色
STICKS = {
    2: [(.5, .27, _G), (.5, .73, _G)],
    3: [(.5, .27, _G), (.3, .73, _G), (.7, .73, _G)],
    4: [(.3, .27, _G), (.7, .27, _G), (.3, .73, _G), (.7, .73, _G)],
    5: [(.25, .27, _G), (.75, .27, _G), (.5, .5, _R), (.25, .73, _G), (.75, .73, _G)],
    6: [(x, y, _G) for y in (.27, .73) for x in (.22, .5, .78)],
    7: [(.5, .17, _R)] + [(x, y, _G) for y in (.5, .83) for x in (.22, .5, .78)],
    8: [(x, y, _G) for y in (.27, .73) for x in (.17, .39, .61, .83)],
    9: [(x, y, _R if x == .5 else _G) for y in (.17, .5, .83) for x in (.22, .5, .78)],
}


def _kai(size: int):
    """中文字型(標楷體 → 微軟正黑體 → 細明體)。都沒有就丟例外:Pillow 預設字型畫不出中文,
    會讓不同的牌／棋子長得一樣;讓呼叫端退回 Tk 文字(外審第 1 輪)。"""
    from PIL import ImageFont
    for n in ("kaiu.ttf", "msjhbd.ttc", "mingliub.ttc"):
        p = os.path.join(_FONT_DIR, n)
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    raise RuntimeError("找不到中文字型")


def has_cjk_font() -> bool:
    """有沒有中文字型(便宜的檢查;要畫中文的圖先問,沒有就直接退回 Tk,不白畫一張大圖)。"""
    return any(os.path.isfile(os.path.join(_FONT_DIR, n)) for n in ("kaiu.ttf", "msjhbd.ttc", "mingliub.ttc"))


def _glyph(d, x, y, text, size, color, *, bold=True) -> None:
    d.text((x, y), text, font=_kai(max(4, round(size))), fill=_rgb(color), anchor="mm",
           stroke_width=max(0, round(size * .045)) if bold else 0, stroke_fill=_rgb(color))


def _dot(d, cx, cy, r, color) -> None:
    """筒子的一個圓:外圈色環、白圈、內圈同色、中心點。"""
    c = _rgb(color)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)
    d.ellipse((cx - r * .74, cy - r * .74, cx + r * .74, cy + r * .74), fill=(250, 246, 232))
    d.ellipse((cx - r * .52, cy - r * .52, cx + r * .52, cy + r * .52), fill=c)
    d.ellipse((cx - r * .2, cy - r * .2, cx + r * .2, cy + r * .2), fill=(250, 246, 232))


def _stick(d, cx, cy, sw, sh, color) -> None:
    """條子的一根竹子:圓角長條、上中下三個竹節。"""
    c = _rgb(color)
    dark = _rgb(_mix(color, "#000000", .35))
    d.rounded_rectangle((cx - sw / 2, cy - sh / 2, cx + sw / 2, cy + sh / 2), sw / 2, fill=c)
    for f in (-.5, 0, .5):
        y = cy + sh * f * .9
        d.line((cx - sw * .62, y, cx + sw * .62, y), fill=dark, width=max(1, round(sw * .28)))
    d.line((cx, cy - sh * .4, cx, cy + sh * .4), fill=_rgb(_mix(color, "#ffffff", .45)), width=max(1, round(sw * .16)))


def _bird(d, fx, fy, fw, fh) -> None:
    """一條:原創的簡化孔雀(綠身、紅冠、扇形尾羽)。"""
    cx, cy = fx + fw * .5, fy + fh * .55
    for j in range(5):                                     # 尾羽
        a = math.pi * (.62 + j * .19)
        ex, ey = cx + math.cos(a) * fw * .44, cy + fh * .1 + math.sin(a) * fh * .36
        d.line((cx, cy + fh * .1, ex, ey), fill=_rgb(MJ_GREEN), width=max(1, round(fw * .05)))
        r = fw * .07
        d.ellipse((ex - r, ey - r, ex + r, ey + r), fill=_rgb(MJ_BLUE if j % 2 else MJ_RED))
    d.ellipse((cx - fw * .2, cy - fh * .1, cx + fw * .16, cy + fh * .2), fill=_rgb(MJ_GREEN))       # 身體
    hx, hy, hr = cx + fw * .14, cy - fh * .2, fw * .1
    d.ellipse((hx - hr, hy - hr, hx + hr, hy + hr), fill=_rgb(MJ_GREEN))                            # 頭
    d.polygon([(hx + hr * .7, hy - hr * .2), (hx + hr * 2.1, hy + hr * .25), (hx + hr * .7, hy + hr * .5)],
              fill=_rgb("#d89a1c"))                                                                  # 嘴
    for j in range(3):                                     # 頭冠
        d.ellipse((hx - hr * .9 + j * hr * .7, hy - hr * 2.1, hx - hr * .4 + j * hr * .7, hy - hr * 1.4),
                  fill=_rgb(MJ_RED))
    d.ellipse((hx, hy - hr * .35, hx + hr * .38, hy + hr * .03), fill=(255, 255, 255))               # 眼


def _mj_face(big, t: int, x0: float, y0: float, fw: float, fh: float) -> None:
    from PIL import ImageDraw
    d = ImageDraw.Draw(big)
    m = fw * .1                                            # 牌面留邊
    fx, fy, iw, ih = x0 + m, y0 + m * 1.1, fw - 2 * m, fh - 2.2 * m
    if t < 9:                                              # 萬子:上數字(墨色)、下「萬」(紅)
        _glyph(d, fx + iw / 2, fy + ih * .27, NUM_CN[t], ih * .44, MJ_INK)
        _glyph(d, fx + iw / 2, fy + ih * .75, "萬", ih * .44, MJ_RED, bold=False)
    elif t < 18:                                           # 筒子
        n = t - 8
        if n == 1:
            cx, cy, r = fx + iw / 2, fy + ih / 2, min(iw, ih) * .47
            for j, col in enumerate((MJ_GREEN, MJ_BLUE, MJ_RED, MJ_GREEN)):   # 一筒:多層大圓
                rr = r * (1 - j * .22)
                d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=_rgb(col))
                d.ellipse((cx - rr * .86, cy - rr * .86, cx + rr * .86, cy + rr * .86), fill=(250, 246, 232))
            for j in range(8):
                a = math.tau * j / 8
                px_, py_ = cx + math.cos(a) * r * .62, cy + math.sin(a) * r * .62
                d.ellipse((px_ - r * .07, py_ - r * .07, px_ + r * .07, py_ + r * .07), fill=_rgb(MJ_RED))
            d.ellipse((cx - r * .2, cy - r * .2, cx + r * .2, cy + r * .2), fill=_rgb(MJ_RED))
        else:
            r = min(iw, ih) * {2: .21, 3: .19, 4: .2, 5: .18, 6: .17, 7: .14, 8: .14, 9: .15}[n]
            for px_, py_, col in DOTS[n]:
                _dot(d, fx + iw * px_, fy + ih * py_, r, col)
    elif t < 27:                                           # 條子
        n = t - 17
        if n == 1:
            _bird(d, fx, fy, iw, ih)
        else:
            rows = 3 if n in (7, 9) else 2
            sh = ih * (.27 if rows == 3 else .4)
            sw = iw * (.13 if n == 8 else .15)
            for px_, py_, col in STICKS[n]:
                _stick(d, fx + iw * px_, fy + ih * py_, sw, sh, col)
    elif t < 34:                                           # 字牌
        name = HONORS[t - 27]
        if name == "白":                                   # 白板:藍色雙框
            for j, lw in ((0, .07), (.17, .035)):
                d.rectangle((fx + iw * (.08 + j), fy + ih * (.06 + j * .8), fx + iw * (.92 - j), fy + ih * (.94 - j * .8)),
                            outline=_rgb(MJ_BLUE), width=max(1, round(iw * lw)))
        else:
            col = {"中": MJ_RED, "發": MJ_GREEN}.get(name, MJ_INK)
            _glyph(d, fx + iw / 2, fy + ih / 2, name, min(iw * 1.02, ih * .8), col)
    else:                                                  # 花牌:字 + 角落編號
        k = t - 34
        col = (MJ_GREEN, MJ_RED, "#b86b12", MJ_BLUE, MJ_RED, "#7b3fa0", MJ_GREEN, "#b86b12")[k]
        _glyph(d, fx + iw / 2, fy + ih * .58, FLOWERS[k], min(iw * .9, ih * .62), col)
        _glyph(d, fx + iw * .16, fy + ih * .1, str(k % 4 + 1), ih * .2, MJ_BLUE if k < 4 else MJ_RED, bold=False)
        for j in range(3):                                 # 小花飾
            cx, cy, r = fx + iw * (.66 + j * .12), fy + ih * .1, iw * .045
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_rgb(col))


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


# ── 象棋:木紋桌面、棋盤、棋子(使用者 2026-12-09:象棋棋盤也要細緻) ────────────────
def _wood(w: int, h: int, light: str, dark: str, seed: int = 11):
    """木紋:橫向拉長的雜訊 + 年輪起伏。"""
    from PIL import Image, ImageFilter
    import random
    rnd = random.Random(seed)
    nw, nh = max(2, w // 24), max(2, h // 2)
    noise = Image.frombytes("L", (nw, nh), bytes(rnd.randrange(0, 256) for _ in range(nw * nh)))
    noise = noise.resize((w, h), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(1.2))
    bands = Image.frombytes("L", (1, h), bytes(int(128 + 127 * math.sin(y / max(1, h) * 38 + math.sin(y / 23) * 2))
                                                for y in range(h))).resize((w, h))
    mask = Image.blend(noise, bands, .45).point([min(255, max(0, int((i - 70) * 1.6))) for i in range(256)])
    return Image.composite(Image.new("RGB", (w, h), _rgb(dark)), Image.new("RGB", (w, h), _rgb(light)),
                           mask.point(lambda v: int(v * .55)))


def draw_wood_table(win, cw: int, ch: int) -> bool:
    """整張畫布鋪深色木頭桌面(象棋)。只留目前大小的一張。"""
    _photos(win).new_frame()
    key = ("wood", int(cw), int(ch))
    cur = getattr(win, "_felt", None)
    if cur is None or cur[0] != key:
        win._felt = None
        try:
            from PIL import ImageDraw, ImageFilter, ImageTk
            img = _wood(max(2, int(cw)), max(2, int(ch)), "#6b4426", "#3e2412")
            dark = img.copy()
            vig = __import__("PIL.Image", fromlist=["Image"]).new("L", img.size, 255)
            ImageDraw.Draw(vig).ellipse((-cw * .2, -ch * .3, cw * 1.2, ch * 1.3), fill=0)
            vig = vig.filter(ImageFilter.GaussianBlur(min(cw, ch) * .12)).point(lambda v: int(v * .5))
            dark.paste((20, 10, 4), (0, 0, img.width, img.height))
            img.paste(dark, (0, 0), vig)
            photo = ImageTk.PhotoImage(img, master=win.cv)
        except Exception as e:  # noqa: BLE001
            global last_error
            last_error = f"wood: {e!r}"
            return False
        win._felt = cur = (key, photo)
    win.cv.create_image(-win.ox / win.s, -win.oy / win.s, image=cur[1], anchor="nw")
    return True


def _xq_board(gap: float, margin: float, line_w: int):
    from PIL import Image, ImageDraw
    k = SS
    river_font = _kai(round(gap * k * .55))              # 先拿字型:沒有就在畫大圖之前失敗(外審第 2 輪)
    g, mg = gap * k, margin * k                          # 小數格距:交叉點跟 Tk 座標完全對齊
    W_, H_ = round((8 * gap + 2 * margin)) * k, round((9 * gap + 2 * margin)) * k
    img = _wood(W_, H_, "#e9c88e", "#c99a5b", seed=5).convert("RGBA")
    d = ImageDraw.Draw(img)
    ink = _rgb("#4a2c12")
    lw = max(1, line_w * k)
    fr = round(mg * .28)                                 # 外框:深色木邊 + 內細線
    d.rectangle((0, 0, W_ - 1, H_ - 1), outline=_rgb("#5a3412"), width=fr)
    d.rectangle((fr, fr, W_ - 1 - fr, H_ - 1 - fr), outline=_rgb("#f6dfae"), width=max(1, k))
    x0, y0 = mg, mg
    x1, y1 = x0 + 8 * g, y0 + 9 * g
    o = round(g * .12)
    d.rectangle((x0 - o, y0 - o, x1 + o, y1 + o), outline=ink, width=lw * 2)       # 外圍粗框
    for r in range(10):
        d.line((x0, y0 + r * g, x1, y0 + r * g), fill=ink, width=lw)
    for c in range(9):
        if c in (0, 8):
            d.line((x0 + c * g, y0, x0 + c * g, y1), fill=ink, width=lw)
        else:
            d.line((x0 + c * g, y0, x0 + c * g, y0 + 4 * g), fill=ink, width=lw)
            d.line((x0 + c * g, y0 + 5 * g, x0 + c * g, y1), fill=ink, width=lw)
    for top in (y0, y0 + 7 * g):                         # 九宮
        d.line((x0 + 3 * g, top, x0 + 5 * g, top + 2 * g), fill=ink, width=lw)
        d.line((x0 + 5 * g, top, x0 + 3 * g, top + 2 * g), fill=ink, width=lw)
    a, b = round(g * .08), round(g * .2)                 # 炮位、兵位的十字角標
    marks = [(1, 2), (7, 2), (1, 7), (7, 7)] + [(c, r) for r in (3, 6) for c in (0, 2, 4, 6, 8)]
    for c, r in marks:
        cx, cy = x0 + c * g, y0 + r * g
        for sx in (-1, 1):
            if (c == 0 and sx < 0) or (c == 8 and sx > 0):
                continue
            for sy in (-1, 1):
                px_, py_ = cx + sx * a, cy + sy * a
                d.line((px_, py_, px_ + sx * b, py_), fill=ink, width=max(1, lw * 3 // 4))
                d.line((px_, py_, px_, py_ + sy * b), fill=ink, width=max(1, lw * 3 // 4))
    river = y0 + 4.5 * g                                 # 楚河 漢界
    for text, cx in (("楚　河", x0 + 2 * g), ("漢　界", x0 + 6 * g)):
        d.text((cx, river), text, font=river_font, fill=_rgb("#6a3c14"), anchor="mm",
               stroke_width=max(1, round(g * .02)), stroke_fill=_rgb("#6a3c14"))
    return img.resize((W_ // k, H_ // k), Image.Resampling.LANCZOS)


def xiangqi_board(gap_px: float, margin_px: float, line_px: int = 2):
    """木紋棋盤(RGBA)。格距 gap_px、四周留 margin_px;左上第一個交叉點在 (margin, margin)。
    不進共用快取(每種視窗大小一張太佔記憶體,外審第 1 輪);視窗用 draw_xiangqi_board 只留目前這張。"""
    global last_error
    g, m = round(max(4.0, gap_px), 2), round(max(2.0, margin_px), 2)
    try:
        return _xq_board(g, m, max(1, int(line_px)))
    except Exception as e:  # noqa: BLE001
        last_error = f"xqboard: {e!r}"
        return None


def draw_xiangqi_board(win, x: float, y: float, gap_px: float, margin_px: float, line_px: int = 2) -> bool:
    """把棋盤貼在基準座標 (x, y)。每個視窗只留目前大小的一張(跟桌面一樣)。"""
    key = (round(gap_px, 2), round(margin_px, 2), int(line_px))
    cur = getattr(win, "_xq_board", None)
    if cur is None or cur[0] != key:
        win._xq_board = None
        img = xiangqi_board(gap_px, margin_px, line_px)
        if img is None:
            return False
        try:
            from PIL import ImageTk
            photo = ImageTk.PhotoImage(img, master=win.cv)
        except Exception as e:  # noqa: BLE001
            global last_error
            last_error = f"ImageTk: {e!r}"
            return False
        win._xq_board = cur = (key, photo)
    win.cv.create_image(x, y, image=cur[1], anchor="nw")
    return True


def _xq_piece(text: str, red: bool, dpx: int):
    from PIL import Image, ImageDraw, ImageFilter
    k = SS
    glyph_font = _kai(round(dpx * k / 2 * 1.12))         # 先拿字型,沒有就不畫
    p = pad(dpx)
    n = (dpx + 2 * p) * k
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    c, r = n / 2, dpx * k / 2
    sh = Image.new("L", (n, n), 0)                       # 陰影
    ImageDraw.Draw(sh).ellipse((c - r + r * .05, c - r + r * .14, c + r + r * .05, c + r + r * .14), fill=140)
    sh = sh.filter(ImageFilter.GaussianBlur(r * .1))
    shadow = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    shadow.putalpha(sh)
    img.alpha_composite(shadow)
    d = ImageDraw.Draw(img)
    d.ellipse((c - r, c - r + r * .1, c + r, c + r + r * .1), fill=_rgb("#9a6a36"))      # 側面厚度
    face = Image.new("L", (n, n), 0)                     # 頂面:左上亮、右下暗的放射漸層
    ImageDraw.Draw(face).ellipse((c - r, c - r, c + r, c + r), fill=255)
    grad = Image.radial_gradient("L").resize((int(r * 2.6), int(r * 2.6)))
    lit = Image.new("RGB", (n, n), _rgb("#d9b27a"))
    lit.paste(Image.composite(Image.new("RGB", grad.size, _rgb("#d9b27a")), Image.new("RGB", grad.size, _rgb("#f8e6c2")),
                              grad), (int(c - r * 1.6), int(c - r * 1.6)))
    lit.putalpha(face)
    img.alpha_composite(lit.convert("RGBA") if lit.mode != "RGBA" else lit)
    d = ImageDraw.Draw(img)
    d.ellipse((c - r, c - r, c + r, c + r), outline=_rgb("#8a5a28"), width=max(1, round(r * .05)))
    ink = _rgb("#b3221b" if red else "#1d1a16")
    rr = r * .8                                           # 刻線圈
    d.ellipse((c - rr, c - rr, c + rr, c + rr), outline=ink, width=max(1, round(r * .045)))
    d.text((c, c - r * .02), text, font=glyph_font, fill=ink, anchor="mm",
           stroke_width=max(1, round(r * .045)), stroke_fill=ink)
    return img.resize((dpx + 2 * p, dpx + 2 * p), Image.Resampling.LANCZOS)


def xiangqi_piece(text: str, red: bool, dpx: int):
    """木頭棋子(RGBA,含 pad 透明邊)。dpx 是棋子直徑(像素)。"""
    return _remember(("xqpiece", text, red, int(dpx)), lambda: _xq_piece(text, red, max(8, int(dpx))))
