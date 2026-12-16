# -*- coding: utf-8 -*-
"""戀愛遊戲的高畫質繪圖(使用者 2026-12-09:畫風改用 Pillow)。

scenes.py、portrait.py 的繪圖函式都是對「Canvas」下指令。這裡提供一個用 Pillow 實作的同名介面
(PilCanvas):先放大 SS 倍畫,再用 LANCZOS 縮小 → 邊緣抗鋸齒;原本用 stipple 網點假裝的半透明,
在這裡是真的 alpha。另外多了 Tk 沒有的 glow()/shade()/grad_poly(),繪圖函式用
`getattr(cv, "hifi", False)` 判斷,只有高畫質時才加柔光、漸層、輪廓光。

文字(場景名稱、招牌)不畫進圖裡,收集在 cv.texts,由呼叫端用 Tk 疊在圖上(字型清楚、可縮放)。
Pillow 不能用或畫圖出錯時,呼叫端退回原本的 Tk 向量圖。
"""
from __future__ import annotations

import math
from typing import Optional

SS = 3                                   # 超取樣倍數
_STIPPLE = {"gray12": .16, "gray25": .3, "gray50": .5, "gray75": .75}
last_error: Optional[str] = None         # 最近一次高畫質繪圖失敗的原因(退回向量圖時)


def _rgb(color: str) -> tuple:
    c = color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def _pairs(args) -> list:
    flat: list = []
    for a in args:
        if isinstance(a, (list, tuple)):
            flat.extend(a)
        else:
            flat.append(a)
    return [(float(flat[i]), float(flat[i + 1])) for i in range(0, len(flat) - 1, 2)]


def _quad(p0, c, p1, n=10) -> list:
    out = []
    for k in range(1, n + 1):
        t = k / n
        a, b, d = (1 - t) ** 2, 2 * (1 - t) * t, t * t
        out.append((a * p0[0] + b * c[0] + d * p1[0], a * p0[1] + b * c[1] + d * p1[1]))
    return out


def smooth_closed(pts: list) -> list:
    """Tk 的 smooth=True 多邊形:曲線通過相鄰兩點的中點,每個點是二次貝茲的控制點(重複的點=尖角)。"""
    n = len(pts)
    if n < 3:
        return pts
    mid = [((pts[i][0] + pts[(i + 1) % n][0]) / 2, (pts[i][1] + pts[(i + 1) % n][1]) / 2) for i in range(n)]
    out = [mid[-1]]
    for i in range(n):
        out += _quad(mid[i - 1], pts[i], mid[i])
    return out


def smooth_open(pts: list) -> list:
    """Tk 的 smooth=True 折線:頭尾固定,中間同樣走中點。"""
    n = len(pts)
    if n < 3:
        return pts
    if n == 3:
        return [pts[0]] + _quad(pts[0], pts[1], pts[2], 16)
    mid = [((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2) for i in range(n - 1)]
    out = [pts[0]] + _quad(pts[0], pts[1], mid[1])
    for i in range(2, n - 2):
        out += _quad(mid[i - 1], pts[i], mid[i])
    out += _quad(mid[n - 3], pts[n - 2], pts[n - 1])
    return out


class PilCanvas:
    """Tk Canvas 子集合(create_polygon/line/oval/arc/rectangle/text)的 Pillow 版本。"""

    hifi = True

    def __init__(self, w: int, h: int, *, scale: float = 1.0, bg: Optional[str] = None) -> None:
        from PIL import Image
        self.k = scale * SS                     # 基準座標 → 超取樣像素
        self.size = (max(1, round(w * scale)), max(1, round(h * scale)))
        big = (self.size[0] * SS, self.size[1] * SS)
        self.img = Image.new("RGBA", big, (0, 0, 0, 0) if bg is None else _rgb(bg) + (255,))
        self.texts: list = []                   # (x, y, kwargs) 交給 Tk 疊上去
        self.scale = scale
        self._post: list = []                   # 縮小之後才做的後製(在小圖上做快得多)

    # ── 內部 ──
    def _p(self, pts) -> list:
        return [(x * self.k, y * self.k) for x, y in pts]

    def _layer(self):
        from PIL import Image
        return Image.new("RGBA", self.img.size, (0, 0, 0, 0))

    def _paint(self, draw_fn, color: str, alpha: float = 1.0, blur: float = 0.0) -> None:
        """在遮罩上畫,再用 color/alpha 疊上去(半透明、柔邊都走這裡)。"""
        from PIL import Image, ImageDraw, ImageFilter
        mask = Image.new("L", self.img.size, 0)
        draw_fn(ImageDraw.Draw(mask))
        box = mask.getbbox()
        if box is None:
            return
        pad = int(blur * self.k * 3) + 2                 # 只處理畫到的那一塊(整張模糊太慢)
        w, h = self.img.size
        box = (max(0, box[0] - pad), max(0, box[1] - pad), min(w, box[2] + pad), min(h, box[3] + pad))
        mask = mask.crop(box)
        if blur > 0:
            mask = mask.filter(ImageFilter.GaussianBlur(blur * self.k))
        if alpha < 1:
            mask = mask.point(lambda v: int(v * alpha))
        solid = Image.new("RGBA", mask.size, _rgb(color) + (255,))
        solid.putalpha(mask)
        self.img.alpha_composite(solid, (box[0], box[1]))

    def _opaque(self, color, stipple) -> tuple:
        if not color:
            return None, 1.0
        return color, _STIPPLE.get(stipple or "", 1.0)

    # ── Tk 介面 ──
    def create_polygon(self, *args, fill="", outline="", width=1, smooth=False, stipple="", **_kw) -> None:
        pts = _pairs(args)
        if smooth:
            pts = smooth_closed(pts)
        pts = self._p(pts)
        if len(pts) < 3:
            return
        color, alpha = self._opaque(fill, stipple)
        if color:
            self._fill(pts, color, alpha)
        if outline:
            self._stroke(pts + [pts[0]], outline, width)

    def _fill(self, pts, color, alpha) -> None:
        if alpha >= 1:
            from PIL import ImageDraw
            ImageDraw.Draw(self.img).polygon(pts, fill=_rgb(color) + (255,))
        else:
            self._paint(lambda d: d.polygon(pts, fill=255), color, alpha)

    def _stroke(self, pts, color, width, alpha=1.0, cap="round") -> None:
        from PIL import ImageDraw
        w = max(1, round(float(width) * self.k))

        def go(d, fill):
            d.line(pts, fill=fill, width=w, joint="curve")
            if cap == "round" and w > 2:
                r = w / 2
                for x, y in (pts[0], pts[-1]):
                    d.ellipse((x - r, y - r, x + r, y + r), fill=fill)
        if alpha >= 1:
            go(ImageDraw.Draw(self.img), _rgb(color) + (255,))
        else:
            self._paint(lambda d: go(d, 255), color, alpha)

    def create_line(self, *args, fill="#000000", width=1, smooth=False, stipple="", capstyle="round", **_kw) -> None:
        pts = _pairs(args)
        if smooth:
            pts = smooth_open(pts)
        if len(pts) < 2 or not fill:
            return
        self._stroke(self._p(pts), fill, width, _STIPPLE.get(stipple or "", 1.0), capstyle)

    def _box(self, x1, y1, x2, y2) -> tuple:
        a, b = sorted((x1, x2)), sorted((y1, y2))
        return a[0] * self.k, b[0] * self.k, a[1] * self.k, b[1] * self.k

    def create_oval(self, x1, y1, x2, y2, fill="", outline="", width=1, stipple="", **_kw) -> None:
        from PIL import ImageDraw
        box = self._box(x1, y1, x2, y2)
        color, alpha = self._opaque(fill, stipple)
        if color:
            if alpha >= 1:
                ImageDraw.Draw(self.img).ellipse(box, fill=_rgb(color) + (255,))
            else:
                self._paint(lambda d: d.ellipse(box, fill=255), color, alpha)
        if outline:
            ImageDraw.Draw(self.img).ellipse(box, outline=_rgb(outline) + (255,),
                                             width=max(1, round(float(width) * self.k)))

    def create_rectangle(self, x1, y1, x2, y2, fill="", outline="", width=1, stipple="", **_kw) -> None:
        from PIL import ImageDraw
        box = self._box(x1, y1, x2, y2)
        color, alpha = self._opaque(fill, stipple)
        if color:
            if alpha >= 1:
                ImageDraw.Draw(self.img).rectangle(box, fill=_rgb(color) + (255,))
            else:
                self._paint(lambda d: d.rectangle(box, fill=255), color, alpha)
        if outline:
            ImageDraw.Draw(self.img).rectangle(box, outline=_rgb(outline) + (255,),
                                               width=max(1, round(float(width) * self.k)))

    def create_arc(self, x1, y1, x2, y2, start=0.0, extent=90.0, style="pieslice", fill="", outline="",
                   width=1, **_kw) -> None:
        from PIL import ImageDraw
        box = self._box(x1, y1, x2, y2)
        a, b = -(start + extent), -start               # Tk 逆時針、Pillow 順時針
        d = ImageDraw.Draw(self.img)
        if style == "arc":
            d.arc(box, a, b, fill=_rgb(outline or fill or "#000000") + (255,),
                  width=max(1, round(float(width) * self.k)))
        elif style == "chord":
            d.chord(box, a, b, fill=_rgb(fill) + (255,) if fill else None)
        else:
            d.pieslice(box, a, b, fill=_rgb(fill) + (255,) if fill else None)

    def create_text(self, x, y, **kw) -> None:
        self.texts.append((x, y, kw))

    # ── 高畫質才有的 ──
    def glow(self, cx, cy, rx, ry, color, alpha=.45, blur=None) -> None:
        """柔光:模糊的橢圓,疊在下面的圖上。"""
        box = self._box(cx - rx, cy - ry, cx + rx, cy + ry)
        self._paint(lambda d: d.ellipse(box, fill=255), color, alpha, blur if blur is not None else max(rx, ry) * .45)

    def shade(self, pts, color, alpha=1.0, blur=0.0, smooth=True) -> None:
        """半透明/柔邊的色塊(陰影、腮紅、輪廓光)。pts 是 (x, y) 串列。"""
        p = self._p(smooth_closed(list(pts)) if smooth else list(pts))
        self._paint(lambda d: d.polygon(p, fill=255), color, alpha, blur)

    def soft_line(self, pts, color, width, alpha=1.0, blur=0.0, smooth=True) -> None:
        p = self._p(smooth_open(list(pts)) if smooth else list(pts))
        w = max(1, round(width * self.k))
        self._paint(lambda d: d.line(p, fill=255, width=w, joint="curve"), color, alpha, blur)

    def grad_poly(self, pts, top: str, bottom: str, y1: float, y2: float, smooth=True, alpha=1.0) -> None:
        """垂直漸層填色的多邊形(y1 處是 top 色、y2 處是 bottom 色)。"""
        from PIL import Image, ImageDraw
        p = self._p(smooth_closed(list(pts)) if smooth else list(pts))
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).polygon(p, fill=int(255 * alpha))
        box = mask.getbbox()
        if box is None:
            return
        grad = _vgrad((box[2] - box[0], box[3] - box[1]), top, bottom, y1 * self.k - box[1], y2 * self.k - box[1],
                      mask.crop(box))
        self.img.alpha_composite(grad, (box[0], box[1]))

    def grad_rect(self, x1, y1, x2, y2, top: str, bottom: str) -> None:
        self.grad_poly([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], top, bottom, y1, y2, smooth=False)

    def blur_region(self, x1, y1, x2, y2, radius) -> None:
        """景深:把某塊區域模糊(遠景)。縮小後才做。"""
        self._post.append(lambda: self._blur_region(x1, y1, x2, y2, radius))

    def bloom(self, threshold=210, alpha=.55, radius=10) -> None:
        """亮的地方往外暈開一點(燈、月亮、水晶燈)。縮小後才做。"""
        self._post.append(lambda: self._bloom(threshold, alpha, radius))

    def vignette(self, strength=.3) -> None:
        """四角壓暗(視線集中到畫面中央)。縮小後才做。"""
        self._post.append(lambda: self._vignette(strength))

    def _blur_region(self, x1, y1, x2, y2, radius) -> None:
        from PIL import ImageFilter
        a, b, c, d = self._box(x1, y1, x2, y2)
        box = (int(a), int(b), int(c), int(d))
        part = self.img.crop(box).filter(ImageFilter.GaussianBlur(radius * self.k))
        self.img.paste(part, box)

    def _bloom(self, threshold, alpha, radius) -> None:
        from PIL import Image, ImageChops, ImageFilter
        rgb = self.img.convert("RGB")
        lum = rgb.convert("L").point(lambda v: 255 if v >= threshold else 0)
        glow = Image.composite(rgb, Image.new("RGB", rgb.size, 0), lum)
        glow = glow.filter(ImageFilter.GaussianBlur(radius * self.k))
        glow = glow.point(lambda v: int(v * alpha))
        out = ImageChops.screen(rgb, glow).convert("RGBA")
        out.putalpha(self.img.getchannel("A"))
        self.img = out

    def _vignette(self, strength) -> None:
        from PIL import Image, ImageDraw, ImageFilter
        w, h = self.img.size
        mask = Image.new("L", (w, h), 255)
        ImageDraw.Draw(mask).ellipse((-w * .15, -h * .25, w * 1.15, h * 1.2), fill=0)
        mask = mask.filter(ImageFilter.GaussianBlur(min(w, h) * .12)).point(lambda v: int(v * strength))
        dark = Image.new("RGBA", (w, h), (12, 8, 20, 255))
        dark.putalpha(mask)
        self.img.alpha_composite(dark)

    def result(self):
        from PIL import Image
        self.img = self.img.resize(self.size, Image.Resampling.LANCZOS)
        self.k = self.scale
        for fx in self._post:
            fx()
        self._post = []
        return self.img


def _vgrad(size, top: str, bottom: str, y1: float, y2: float, mask):
    from PIL import Image
    w, h = size
    a, b = _rgb(top), _rgb(bottom)
    span = max(1.0, y2 - y1)
    data = []
    for y in range(h):
        t = min(1.0, max(0.0, (y - y1) / span))
        data += [int(a[i] + (b[i] - a[i]) * t) for i in range(3)]
    col = Image.frombytes("RGB", (1, h), bytes(data))
    img = col.resize((w, h)).convert("RGBA")
    img.putalpha(mask)
    return img


# ── 給 UI 用的快取 ──────────────────────────────────────────────────────
_cache: dict = {}
_CACHE_MAX = 24


def _remember(key, value):
    if len(_cache) >= _CACHE_MAX:
        _cache.pop(next(iter(_cache)))
    _cache[key] = value
    return value


def scene_image(scene: str, scale: float):
    """場景背景 → (PIL Image, texts)。失敗回傳 None(呼叫端退回向量圖)。"""
    global last_error
    from . import cg_pack
    # 手繪背景還沒下載好時先畫程式的;到了以後 key 不同,不會一直拿到舊的
    key = ("scene", scene, round(scale, 3), cg_pack.ready(f"bg_{scene}"))
    if key in _cache:
        return _cache[key]
    try:
        from . import scenes
        painted = _painted_scene(scene, scale)          # 使用者交付的手繪背景(cg_pack 的 bg_<場景>)
        if painted is not None:
            return _remember(key, painted)
        cv = PilCanvas(scenes.W, scenes.H, scale=scale, bg="#000000")
        scenes.draw(cv, scene, "bg")
        return _remember(key, (cv.result().convert("RGB"), cv.texts))
    except Exception as e:  # noqa: BLE001 — 退回向量圖,留下原因方便查
        last_error = f"scene {scene}: {e!r}"
        return None


def _painted_scene(scene: str, scale: float):
    """手繪背景 → (PIL Image, 場景名稱文字);沒有或讀不了回 None(改用程式畫的)。"""
    from . import cg_pack, scenes
    try:
        data = cg_pack.load(f"bg_{scene}")
        if not data:
            return None
        import io

        from PIL import Image
        img = Image.open(io.BytesIO(data)).convert("RGB")
        w, h = max(1, round(scenes.W * scale)), max(1, round(scenes.H * scale))
        s = max(w / img.width, h / img.height)
        img = img.resize((max(w, round(img.width * s)), max(h, round(img.height * s))), Image.Resampling.LANCZOS)
        left, top = (img.width - w) // 2, (img.height - h) // 2
        img = img.crop((left, top, left + w, top + h))
    except Exception:  # noqa: BLE001 — 壞掉就用程式畫的背景
        return None
    name = scenes.SCENES.get(scene, {}).get("name", "")
    text = {"anchor": "nw", "text": name, "font": ("Microsoft JhengHei UI", 9),
            "fill": "#ffffff" if scene in scenes.DARK else "#556"}
    return img, [(12, 12, text)]


def portrait_image(who: str, expr: str, gender: str, cx: float, top: float, scale: float):
    """角色立繪 → (透明背景 PIL Image, 左上角基準座標)。失敗回傳 None。"""
    global last_error
    key = ("char", who, expr, gender, round(scale, 3))
    box_w = 360                                 # 角色畫在 (cx-180, top-60) 起的 360×470 區塊
    origin = (cx - box_w / 2, top - 60)
    if key in _cache:                           # 快取只存圖;位置每次依 cx/top 算(外審第 1 輪)
        return _cache[key], origin
    try:
        from . import portrait
        cv = PilCanvas(box_w, 470, scale=scale)
        portrait.draw_vector(cv, who, expr, gender, box_w / 2, 60, "char")
        img = cv.result()
        return _remember(key, _with_shadow(img, scale)), origin
    except Exception as e:  # noqa: BLE001
        last_error = f"portrait {who}/{expr}: {e!r}"
        return None


def ellipse_points(cx, cy, rx, ry, n=32) -> list:
    return [(cx + rx * math.cos(math.tau * k / n), cy + ry * math.sin(math.tau * k / n)) for k in range(n)]


def _with_shadow(img, scale: float):
    """角色後面淡淡的投影,跟背景分開(不會像貼紙)。"""
    from PIL import Image, ImageFilter
    a = img.getchannel("A")
    shadow = Image.new("RGBA", img.size, (10, 6, 20, 0))
    shadow.putalpha(a.filter(ImageFilter.GaussianBlur(6 * scale)).point(lambda v: int(v * .35)))
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(shadow, (round(5 * scale), round(3 * scale)))
    out.alpha_composite(img)
    return out
