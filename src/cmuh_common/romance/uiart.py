# -*- coding: utf-8 -*-
"""戀愛遊戲的介面元件(使用者 2026-12-09:優化整個戀愛故事的介面、互動體驗與手感)。

用 Pillow 畫成帶透明度的圖(3 倍超取樣後縮小,邊緣平滑),由 ui.py 貼到 Canvas 上:
  - 對話框:半透明的圓角面板、柔和陰影、內框細線(看得到背後的場景)。
  - 名牌:漸層的圓角膠囊。
  - 按鈕:一般／滑鼠移上去(發亮)兩種狀態;選項、標題選單、結局畫面共用。
  - 數值提示(「好感 +3」):小膠囊。
  - 全黑的半透明遮罩:換場景時淡入用。
全部依像素大小快取;Pillow 不能用時回傳 None,ui.py 會退回原本的 Tk 方塊。
"""
from __future__ import annotations

from typing import Optional

SS = 3
_cache: dict = {}
last_error: Optional[str] = None


def _rgb(c: str) -> tuple:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def _memo(key, make):
    global last_error
    if key in _cache:
        return _cache[key]
    try:
        img = make()
    except Exception as e:  # noqa: BLE001
        last_error = f"{key[0]}: {e!r}"
        return None
    if len(_cache) > 200:
        _cache.clear()
    _cache[key] = img
    return img


def _vgrad(w: int, h: int, top: tuple, bottom: tuple):
    from PIL import Image
    data = bytearray()
    for y in range(h):
        t = y / max(1, h - 1)
        data += bytes(int(top[i] + (bottom[i] - top[i]) * t) for i in range(4))
    return Image.frombytes("RGBA", (1, h), bytes(data)).resize((w, h))


def _panel(w: int, h: int, *, radius: float, top: tuple, bottom: tuple, border: Optional[str], border_w: float,
           inner: Optional[str] = None, shadow: float = 0.0, glow: Optional[str] = None):
    """圓角面板(含 pad 透明邊放陰影/光暈),回傳 (圖, pad 像素)。"""
    from PIL import Image, ImageDraw, ImageFilter
    pad = max(2, round(max(shadow, 6 if glow else 0)))
    k = SS
    W_, H_ = (w + 2 * pad) * k, (h + 2 * pad) * k
    img = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    box = (pad * k, pad * k, (pad + w) * k, (pad + h) * k)
    r = radius * k
    if shadow:
        m = Image.new("L", (W_, H_), 0)
        ImageDraw.Draw(m).rounded_rectangle((box[0], box[1] + shadow * k * .5, box[2], box[3] + shadow * k * .5), r,
                                            fill=110)
        m = m.filter(ImageFilter.GaussianBlur(shadow * k * .6))
        sh = Image.new("RGBA", (W_, H_), (40, 10, 25, 0))
        sh.putalpha(m)
        img.alpha_composite(sh)
    if glow:
        m = Image.new("L", (W_, H_), 0)
        ImageDraw.Draw(m).rounded_rectangle(box, r, fill=200)
        m = m.filter(ImageFilter.GaussianBlur(5 * k))
        gl = Image.new("RGBA", (W_, H_), _rgb(glow) + (0,))
        gl.putalpha(m)
        img.alpha_composite(gl)
    mask = Image.new("L", (W_, H_), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, r, fill=255)
    fill = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    fill.paste(_vgrad(box[2] - box[0], box[3] - box[1], top, bottom), (box[0], box[1]))
    clear = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    img.alpha_composite(Image.composite(fill, clear, mask))
    d = ImageDraw.Draw(img)
    if border:
        d.rounded_rectangle(box, r, outline=_rgb(border) + (255,), width=max(1, round(border_w * k)))
    if inner:
        o = round((border_w + 3) * k)
        d.rounded_rectangle((box[0] + o, box[1] + o, box[2] - o, box[3] - o), max(1, r - o),
                            outline=_rgb(inner) + (255,), width=max(1, k))
    return img.resize((w + 2 * pad, h + 2 * pad), Image.Resampling.LANCZOS), pad


def textbox(w: int, h: int):
    """對話框(半透明)。回傳 (圖, pad)。"""
    return _memo(("textbox", w, h), lambda: _panel(
        w, h, radius=max(6, h * .09), top=(255, 252, 249, 238), bottom=(255, 240, 244, 232), border="#b0566f",
        border_w=max(1.5, w / 400), inner="#f1c4cf", shadow=max(4, h * .05)))


def nameplate(w: int, h: int):
    return _memo(("name", w, h), lambda: _panel(
        w, h, radius=h / 2, top=(201, 104, 132, 255), bottom=(138, 47, 74, 255), border="#ffffff",
        border_w=max(1.0, h / 18), shadow=max(2, h * .15)))


def button(w: int, h: int, hover: bool = False):
    if hover:
        return _memo(("btn", w, h, True), lambda: _panel(
            w, h, radius=h / 2, top=(255, 226, 236, 255), bottom=(247, 184, 202, 255), border="#b0566f",
            border_w=max(1.5, h / 16), glow="#ff9fbb", shadow=max(2, h * .1)))
    return _memo(("btn", w, h, False), lambda: _panel(
        w, h, radius=h / 2, top=(255, 255, 255, 245), bottom=(255, 238, 243, 245), border="#c98097",
        border_w=max(1.2, h / 20), shadow=max(2, h * .1)))


def pill(w: int, h: int, color: str):
    c = _rgb(color)
    return _memo(("pill", w, h, color), lambda: _panel(
        w, h, radius=h / 2, top=c + (240,), bottom=tuple(max(0, v - 30) for v in c) + (240,), border="#ffffff",
        border_w=max(1.0, h / 14), shadow=max(2, h * .12)))


def veil(w: int, h: int, alpha: int):
    """全黑遮罩(換場景淡入用)。"""
    def make():
        from PIL import Image
        return Image.new("RGBA", (w, h), (8, 4, 10, alpha)), 0
    return _memo(("veil", w, h, alpha), make)


def faded(img, alpha: float):
    """把一張 RGBA 圖整體變淡(立繪淡入用)。"""
    a = img.getchannel("A").point(lambda v: int(v * alpha))
    out = img.copy()
    out.putalpha(a)
    return out
