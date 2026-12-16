# -*- coding: utf-8 -*-
"""戀愛遊戲的角色立繪(使用者 2026-12-04:要 BL／乙女向霸總遊戲那種帥、漂亮的畫風)。

兩種來源,優先順序:
  1. 圖檔:`romance/art/<角色>_<性別>_<表情>.png` 或 `<角色>_<性別>.png`(或不分性別的
     `<角色>_<表情>.png`、`<角色>.png`)。放進去就自動取代程式畫的版本,高度建議 360 像素左右、
     背景透明。只放有授權的圖(自己畫、自己用 AI 工具產生、或買斷授權)。
  2. 沒有圖檔:用 Canvas 畫動漫風半身像 —— 尖下巴、細長眉、帶反光的大眼睛、一束一束的瀏海、
     西裝翻領／白袍／刷手服。全部是向量圖形,沒有任何外部素材。

純繪圖函式:draw(cv, who, expr, gender, cx, top, tag)。座標用 820×520 的基準,呼叫端再整體縮放。
"""
from __future__ import annotations

import os
from typing import Optional

ART_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "art")
EXPRESSIONS = ("normal", "smile", "smirk", "cold", "blush", "sad", "surprised", "tender")
# 程式畫的立繪沒有的表情,借用最接近的(tender 溫柔凝視 → smile)
VECTOR_EXPR = {"tender": "smile"}

# 角色造型:頭髮(底、陰影、亮光)、眼睛(外圈、內圈)、髮型、眼型、服裝
STYLES = {
    "gu": {"hair": ("#1b1d2b", "#0d0e17", "#4a5577"), "eye": ("#1f2f4d", "#5b7fb8"), "outfit": "suit",
           "suit": ("#1a2238", "#10162a"), "tie": ("#6e1830", "#4f0f22"), "shirt": "#f6f7fb",
           "hair_m": "sweep", "hair_f": "long", "eyes": "sharp"},
    "lin": {"hair": ("#7a5238", "#5a3a26", "#b0835e"), "eye": ("#4a3424", "#9a6b45"), "outfit": "coat",
            "inner": ("#4f86c6", "#3b6aa3"), "hair_m": "soft", "hair_f": "soft", "eyes": "gentle", "glasses": True},
    "xia": {"hair": ("#d98a3a", "#b0682a", "#f6c27a"), "eye": ("#7a4a1a", "#d99a4a"), "outfit": "scrub",
            "inner": ("#2f9e98", "#237a75"), "hair_m": "messy", "hair_f": "messy", "eyes": "round"},
    # 陸星野(BL 線):整形外科 R2,深棕偏黑、側分露出一邊額頭與眉毛(跟顧言澈的斜瀏海分得出來)、
    # 兩側短髮往外翹、銳利的眼、深藍刷手服外披白袍
    "lu": {"hair": ("#2a211c", "#140f0c", "#7a6656"), "eye": ("#2a1f18", "#8a6a4a"), "outfit": "coat",
           "inner": ("#2c3e66", "#1f2d4d"), "hair_m": "part", "hair_f": "soft", "eyes": "sharp"},
    # 白芷(門診護理師)、程遠(個管師):交付圖檔前的程式立繪(使用者 2026-12-09)
    "bai": {"hair": ("#3b2a22", "#24170f", "#8a6a55"), "eye": ("#3a2418", "#8a5a3a"), "outfit": "scrub",
            "inner": ("#e893aa", "#c96f88"), "hair_m": "neat", "hair_f": "long", "eyes": "gentle"},
    "cheng": {"hair": ("#1e1e24", "#0f0f14", "#5a5f70"), "eye": ("#2a2a33", "#6a6f80"), "outfit": "suit",
              "suit": ("#8a95a3", "#6b7684"), "tie": ("#2f4a6e", "#22375a"), "shirt": "#fbfbfd",
              "hair_m": "neat", "hair_f": "soft", "eyes": "gentle"},
    "boss": {"hair": ("#a9a9b0", "#82828a", "#d6d6dc"), "eye": ("#3a3a3a", "#6a6a6a"), "outfit": "coat",
             "inner": ("#8fa3b8", "#6f8399"), "tie": ("#3b5b7a", "#2a4560"), "hair_m": "neat", "hair_f": "neat",
             "eyes": "small", "age": True},
    "inv": {"hair": ("#262626", "#141414", "#555555"), "eye": ("#3a2a1a", "#6a4a2a"), "outfit": "suit",
            "suit": ("#5a4630", "#3f311f"), "tie": ("#c9a227", "#9a7a18"), "shirt": "#f1e6d2",
            "hair_m": "slick", "hair_f": "slick", "eyes": "small", "mustache": True},
}
SKIN = ("#fde6d8", "#f2c7b3", "#e8a99a")      # 底色、陰影、線條
LINE = "#3a2422"


def _mix(c1: str, c2: str, t: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b, strict=True))


def _sharp(*pts) -> list:
    """smooth 多邊形裡重複的點會變成尖角(髮尾、下巴用)。"""
    out: list = []
    for p in pts:
        out += [p[0], p[1], p[0], p[1]]
    return out


def _flat(*pts) -> list:
    out: list = []
    for p in pts:
        out += [p[0], p[1]]
    return out


# ── 圖檔 ──────────────────────────────────────────────────────────────
_photo_cache: dict = {}
last_art_error: Optional[str] = None          # 最近一次圖檔載入失敗的原因(退回程式畫的版本時)


def _names(who: str, gender: str, expr: str) -> tuple:
    return (f"{who}_{gender}_{expr}", f"{who}_{gender}", f"{who}_{expr}", who)


def art_path(who: str, gender: str, expr: str) -> Optional[str]:
    """romance/art/ 裡自己放的 PNG(開發機或手動 git pull 的電腦;優先於打包的立繪)。"""
    for name in _names(who, gender, expr):
        p = os.path.join(ART_DIR, name + ".png")
        if os.path.isfile(p):
            return p
    return None


def pack_name(who: str, gender: str, expr: str) -> Optional[str]:
    """交付的立繪(assets/romance/art,背景下載):先用已經下載好的,都還沒到就回最想要的那張。"""
    from . import art_pack
    names = [n for n in _names(who, gender, expr) if art_pack.has(n)]
    return next((n for n in names if art_pack.ready(n)), names[0] if names else None)


def has_art(who: str, gender: str, expr: str) -> bool:
    return art_path(who, gender, expr) is not None or pack_name(who, gender, expr) is not None


def art_image(who: str, gender: str, expr: str):
    """立繪的 PIL 圖(RGBA):先找 art/ 的 PNG,再找打包的 WebP。都沒有或讀不了回 None。"""
    global last_art_error
    src = art_path(who, gender, expr)
    try:
        from PIL import Image
        if src is not None:
            with Image.open(src) as im:
                return im.convert("RGBA")
        name = pack_name(who, gender, expr)
        if name is None:
            return None
        import io
        from . import art_pack
        data = art_pack.load(name)
        if not data:
            return None
        with Image.open(io.BytesIO(data)) as im:
            return im.convert("RGBA")
    except Exception as e:  # noqa: BLE001 — 圖壞了就退回程式畫的
        last_art_error = f"{src or who}: {e!r}"
        return None


def _ratio(k: float) -> tuple:
    """螢幕縮放 k(例如 1.25、1.5、2)→ (放大, 縮小) 的整數倍,誤差在 1/8 以內。"""
    from fractions import Fraction
    f = Fraction(max(1.0, k)).limit_denominator(8)
    return f.numerator, f.denominator


def _photo(cv, path: str, k: float, who_gender_expr: tuple = ()):
    import tkinter as tk
    key = (path, round(k, 2))
    img = _photo_cache.get(key)
    if img is None:
        src = art_image(*who_gender_expr) if who_gender_expr else None
        try:                                                   # Pillow:任意倍率、LANCZOS 平滑縮放
            from PIL import Image, ImageTk
            if src is None:
                if path.startswith("pack:"):
                    raise ValueError(last_art_error or "打包的立繪讀不了")
                with Image.open(path) as f:
                    src = f.convert("RGBA")
            size = (max(1, round(src.width * k)), max(1, round(src.height * k)))
            img = ImageTk.PhotoImage(src.resize(size, Image.Resampling.LANCZOS), master=cv)
        except Exception:  # noqa: BLE001 — 沒有 Pillow 才用 Tk 的整數倍縮放
            if path.startswith("pack:"):
                raise
            img = tk.PhotoImage(master=cv, file=path)
            num, den = _ratio(k)                               # Tk 只能整數倍:放大 num 倍再縮小 den 倍
            if num != den:
                img = img.zoom(num, num)
                if den != 1:
                    img = img.subsample(den, den)
        _photo_cache[key] = img
    return img


# ── 主函式 ────────────────────────────────────────────────────────────
def draw(cv, who: str, expr: str, gender: str, cx: float, top: float, tag: str, *, k: float = 1.0) -> str:
    """畫一個角色。回傳 "image"(用了圖檔,已經是實際像素)或 "vector"(要由呼叫端縮放)。"""
    path = art_path(who, gender, expr) or (pack_name(who, gender, expr) and f"pack:{who}/{gender}/{expr}")
    if path:
        try:
            img = _photo(cv, path, k, (who, gender, expr))
            cv.create_image(cx * k, 368 * k, image=img, anchor="s", tags=tag)
            return "image"
        except Exception as e:  # noqa: BLE001 — 圖壞了就退回程式畫的;留下原因方便查
            global last_art_error
            last_art_error = f"{path}: {e!r}"
    if who not in STYLES:                          # 只有圖檔的角色(沈岸等):圖讀不了就空著,不畫成顧言澈(外審第 2 輪)
        return "none"
    return draw_vector(cv, who, expr, gender, cx, top, tag)


def draw_vector(cv, who: str, expr: str, gender: str, cx: float, top: float, tag: str) -> str:
    """程式畫的立繪。cv 可以是 Tk Canvas,也可以是 paint.PilCanvas(高畫質,多了柔光與陰影)。"""
    st = STYLES.get(who, STYLES["gu"])
    expr = VECTOR_EXPR.get(expr, expr)
    expr = expr if expr in EXPRESSIONS else "normal"
    female = gender == "f"
    hair_style = st["hair_f"] if female else st["hair_m"]
    _back_hair(cv, st, hair_style, female, cx, top, tag)
    _body(cv, st, female, cx, top, tag)
    _neck(cv, cx, top, tag)
    _face(cv, st, female, cx, top, tag)
    _features(cv, st, expr, female, cx, top, tag)
    _front_hair(cv, st, hair_style, female, cx, top, tag)
    if st.get("glasses"):
        _glasses(cv, cx, top, tag)
    return "vector"


def _back_hair(cv, st, style, female, cx, t, tag) -> None:
    base, shade, _light = st["hair"]
    if style == "long":
        cv.create_polygon(_flat((cx - 84, t + 70), (cx - 92, t + 150), (cx - 98, t + 250), (cx - 108, t + 330),
                                (cx - 70, t + 318), (cx - 40, t + 260), (cx + 40, t + 260), (cx + 70, t + 318),
                                (cx + 108, t + 330), (cx + 98, t + 250), (cx + 92, t + 150), (cx + 84, t + 70),
                                (cx, t + 4)), smooth=True, fill=shade, outline="", tags=tag)
    elif style in ("soft", "messy"):
        cv.create_polygon(_flat((cx - 80, t + 80), (cx - 84, t + 170), (cx - 64, t + 200), (cx + 64, t + 200),
                                (cx + 84, t + 170), (cx + 80, t + 80), (cx, t + 6)), smooth=True, fill=shade,
                          outline="", tags=tag)
    else:
        cv.create_polygon(_flat((cx - 78, t + 80), (cx - 80, t + 160), (cx - 60, t + 186), (cx + 60, t + 186),
                                (cx + 80, t + 160), (cx + 78, t + 80), (cx, t + 8)), smooth=True, fill=shade,
                          outline="", tags=tag)
    _ = base


def _body(cv, st, female, cx, t, tag) -> None:
    w = 124 if female else 146                     # 肩寬
    bottom = t + 350
    outfit = st["outfit"]
    if outfit == "suit":
        jacket, jacket_dk = st["suit"]
        cv.create_polygon(_shoulders(cx, t, w, bottom), fill=jacket, outline=LINE, width=2, tags=tag)
        cv.create_polygon(_flat((cx - 30, t + 266), (cx + 30, t + 266), (cx + 22, bottom), (cx - 22, bottom)),
                          fill=st["shirt"], outline="", tags=tag)
        if not female:
            tie, tie_dk = st["tie"]
            cv.create_polygon(_flat((cx - 9, t + 282), (cx + 9, t + 282), (cx + 6, t + 296), (cx - 6, t + 296)),
                              fill=tie_dk, outline="", tags=tag)
            cv.create_polygon(_flat((cx - 6, t + 296), (cx + 6, t + 296), (cx + 13, t + 352), (cx, bottom),
                                    (cx - 13, t + 352)), fill=tie, outline="", tags=tag)
            cv.create_line(cx + 2, t + 300, cx + 8, t + 350, fill=tie_dk, width=2, tags=tag)
        else:
            cv.create_oval(cx - 5, t + 300, cx + 5, t + 310, fill="#e9d9a0", outline="#b89a4a", tags=tag)
        # 襯衫領尖
        for s in (-1, 1):
            cv.create_polygon(_flat((cx + s * 4, t + 270), (cx + s * 30, t + 262), (cx + s * 24, t + 292)),
                              fill=st["shirt"], outline="#c9ccd6", width=1, tags=tag)
        # 西裝翻領
        for s in (-1, 1):
            cv.create_polygon(_flat((cx + s * 30, t + 264), (cx + s * 62, t + 280), (cx + s * 44, t + 300),
                                    (cx + s * 50, t + 312), (cx + s * 22, bottom), (cx + s * 18, t + 330)),
                              fill=jacket_dk, outline=LINE, width=1, tags=tag)
        cv.create_line(cx - w + 30, t + 300, cx - w + 20, bottom, fill=jacket_dk, width=2, tags=tag)
        cv.create_line(cx + w - 30, t + 300, cx + w - 20, bottom, fill=jacket_dk, width=2, tags=tag)
        if getattr(cv, "hifi", False):                 # 肩上的受光面、右側陰面
            cv.shade([(cx - w + 14, t + 292), (cx - w + 36, t + 279), (cx - 62, t + 271), (cx - 40, t + 280),
                      (cx - w + 30, t + 300)], _mix(jacket, "#ffffff", .25), .6, 2)
            cv.shade([(cx + w - 34, t + 280), (cx + w - 3, t + 316), (cx + w, bottom), (cx + w - 40, bottom),
                      (cx + w - 44, t + 300)], "#000000", .3, 4)
    else:
        inner, inner_dk = st["inner"]
        if outfit == "coat":                            # 白袍 + 內搭
            cv.create_polygon(_shoulders(cx, t, w, bottom), fill="#fbfcff", outline="#8e97a8", width=2, tags=tag)
            cv.create_polygon(_flat((cx - 32, t + 266), (cx + 32, t + 266), (cx + 26, bottom), (cx - 26, bottom)),
                              fill=inner, outline="", tags=tag)
            if st.get("tie"):
                tie, _tdk = st["tie"]
                cv.create_polygon(_flat((cx - 7, t + 284), (cx + 7, t + 284), (cx + 11, t + 350), (cx, bottom),
                                        (cx - 11, t + 350)), fill=tie, outline="", tags=tag)
            for s in (-1, 1):
                cv.create_polygon(_flat((cx + s * 32, t + 264), (cx + s * 60, t + 282), (cx + s * 46, t + 304),
                                        (cx + s * 28, bottom), (cx + s * 24, t + 320)),
                                  fill="#eef1f7", outline="#8e97a8", width=1, tags=tag)
            if getattr(cv, "hifi", False):             # 白袍的灰藍陰面與腋下垂褶
                cv.shade([(cx + w - 30, t + 282), (cx + w - 3, t + 316), (cx + w, bottom), (cx + w - 34, bottom),
                          (cx + w - 40, t + 306)], "#8fa0bf", .5, 2.5)
                for s in (-1, 1):
                    cv.soft_line([(cx + s * (w - 24), t + 304), (cx + s * (w - 30), t + 330), (cx + s * (w - 28), bottom)],
                                 "#9aa6bf", 2, .7, .6)
                cv.shade([(cx - w + 12, t + 292), (cx - w + 36, t + 279), (cx - 62, t + 271), (cx - 44, t + 282),
                          (cx - w + 26, t + 298)], "#ffffff", .9, 2)
            cv.create_line(cx - 70, t + 300, cx - 60, t + 340, cx - 30, t + 350, smooth=True, fill="#4a4f5a",
                           width=3, tags=tag)                    # 聽診器
        else:                                           # 刷手服
            cv.create_polygon(_shoulders(cx, t, w, bottom), fill=inner, outline=LINE, width=2, tags=tag)
            cv.create_polygon(_flat((cx - 30, t + 268), (cx + 30, t + 268), (cx, t + 318)), fill=SKIN[0],
                              outline=inner_dk, width=3, tags=tag)
            cv.create_rectangle(cx + 40, t + 320, cx + 80, t + 350, fill=inner_dk, outline="", tags=tag)


def _shoulders(cx, t, w, bottom) -> list:
    """挺直的肩線(西裝墊肩):肩膀高、往外斜一點,不是圓弧。"""
    return _flat((cx - w, bottom), (cx - w + 3, t + 316), (cx - w + 12, t + 292), (cx - w + 34, t + 278),
                 (cx - 62, t + 270), (cx - 30, t + 260), (cx + 30, t + 260), (cx + 62, t + 270),
                 (cx + w - 34, t + 278), (cx + w - 12, t + 292), (cx + w - 3, t + 316), (cx + w, bottom))


def _neck(cv, cx, t, tag) -> None:
    cv.create_polygon(_flat((cx - 20, t + 196), (cx + 20, t + 196), (cx + 21, t + 248), (cx + 30, t + 270),
                            (cx - 30, t + 270), (cx - 21, t + 248)), smooth=False, fill=SKIN[0], outline="", tags=tag)
    cv.create_polygon(_flat((cx - 20, t + 214), (cx, t + 240), (cx + 20, t + 214), (cx + 20, t + 230),
                            (cx, t + 252), (cx - 20, t + 230)), smooth=True, fill=SKIN[1], outline="", tags=tag)
    if getattr(cv, "hifi", False):                     # 下顎在脖子上的影子(柔邊)+ 右側的頸部陰面
        cv.shade([(cx - 22, t + 206), (cx + 22, t + 206), (cx + 22, t + 236), (cx, t + 256), (cx - 22, t + 236)],
                 SKIN[2], .35, 3)
        cv.shade([(cx + 10, t + 200), (cx + 21, t + 200), (cx + 22, t + 248), (cx + 30, t + 270), (cx + 14, t + 270)],
                 SKIN[2], .25, 2, smooth=False)
    cv.create_line(cx - 6, t + 262, cx - 12, t + 268, fill=SKIN[2], tags=tag)       # 鎖骨
    cv.create_line(cx + 6, t + 262, cx + 12, t + 268, fill=SKIN[2], tags=tag)


def _face(cv, st, female, cx, t, tag) -> None:
    chin = 228 if female else 234
    jaw = 50 if female else 54
    for s in (-1, 1):                                  # 耳朵
        cv.create_oval(cx + s * 60 - 7, t + 130, cx + s * 60 + 7, t + 160, fill=SKIN[0], outline=SKIN[2], tags=tag)
    pts = [(cx - 58, t + 70), (cx - 60, t + 128), (cx - jaw, t + 174), (cx - 30, t + 210)]
    left = _flat(*pts)
    right = _flat(*[(2 * cx - x, y) for x, y in reversed(pts)])
    cv.create_polygon(left + _sharp((cx, t + chin)) + right + _flat((cx, t + 50)), smooth=True, fill=SKIN[0],
                      outline=SKIN[2], width=1, tags=tag)
    bangs = st["hair_f" if female else "hair_m"] in ("sweep", "long", "soft", "messy", "part")
    part = st["hair_f" if female else "hair_m"] == "part"
    if part and getattr(cv, "hifi", False):            # 側分:影子只在左半邊的瀏海下
        cv.shade([(cx - 58, t + 96), (cx - 40, t + 128), (cx - 22, t + 120), (cx - 2, t + 112), (cx + 6, t + 84),
                  (cx - 58, t + 80)], SKIN[1], .75, 2.5)
    elif bangs and getattr(cv, "hifi", False):         # 瀏海的影子:柔邊、跟著髮尾起伏
        cv.shade([(cx - 58, t + 96), (cx - 30, t + 124), (cx - 10, t + 112), (cx + 14, t + 128), (cx + 36, t + 114),
                  (cx + 58, t + 120), (cx + 58, t + 92), (cx - 58, t + 84)], SKIN[1], .75, 2.5)
    elif bangs:                                        # 有瀏海才有影子
        cv.create_polygon(_flat((cx - 56, t + 100), (cx - 20, t + 110), (cx + 20, t + 114), (cx + 58, t + 106),
                                (cx + 58, t + 118), (cx + 20, t + 124), (cx - 20, t + 120), (cx - 56, t + 110)),
                          smooth=True, fill=_mix(SKIN[0], SKIN[1], .55), outline="", tags=tag)   # 瀏海的影子
    side = [(cx + 59, t + 118), (cx + 56, t + 168), (cx + 34, t + 206), (cx + 10, t + chin - 6),
            (cx + 26, t + 196), (cx + 44, t + 162), (cx + 50, t + 122)]
    if getattr(cv, "hifi", False):                     # 右側臉頰到下顎線的陰面(邊緣稍微柔一點)
        cv.shade(side, SKIN[1], .9, .8)
    else:
        cv.create_polygon(_flat(*side), smooth=True, fill=SKIN[1], outline="", tags=tag)
    if st.get("age"):
        for s in (-1, 1):
            cv.create_line(cx + s * 30, t + 196, cx + s * 22, t + 208, fill=SKIN[2], tags=tag)
    if getattr(cv, "hifi", False):
        from .paint import ellipse_points
        for s in (-1, 1):                              # 一直都有的淡淡氣色
            cv.shade(ellipse_points(cx + s * 36, t + 186, 18, 8), "#f4a0a8", .22 if female else .14, 5,
                     smooth=False)



def _eye(cv, st, expr, female, ex, ey, s, tag) -> None:
    """s = -1 左眼、1 右眼(外眼角在 ex + s*22)。"""
    kind = st["eyes"]
    outer, inner = st["eye"]
    half = {"sharp": 11, "gentle": 12, "round": 14, "small": 7}[kind]
    if female:
        half += 2
    lid = {"cold": 4, "smirk": 3, "smile": 2, "surprised": -3, "sad": 1}.get(expr, 0)
    top_y = ey - half + lid
    look = -3 if expr == "blush" else 0                 # 害羞:眼神飄開
    drop = 2 if expr == "sad" else 0
    ox, ix = ex + s * 20, ex - s * 15
    # 眼白
    cv.create_polygon(_flat((ox, ey - 1), (ex + s * 6, top_y), (ix, ey - half * .55 + lid * .5),
                            (ix + s * 2, ey + 4), (ex, ey + half * .9), (ox - s * 3, ey + 4)),
                      smooth=True, fill="#ffffff", outline="", tags=tag)
    # 虹膜(漸層:外圈深、下半亮)
    ir = half * .95
    icx, icy = ex + s * 1 + look, ey + 1 + drop
    if getattr(cv, "hifi", False):                     # 上深下亮的漸層虹膜 + 下半部的反光
        from .paint import ellipse_points
        cv.grad_poly(ellipse_points(icx, icy, ir * .85, ir), _mix(outer, "#000000", .35), inner, icy - ir,
                     icy + ir, smooth=False)
        cv.shade(ellipse_points(icx, icy + ir * .45, ir * .55, ir * .35), _mix(inner, "#ffffff", .45), .55,
                 ir * .12, smooth=False)
        cv.create_oval(icx - ir * .85, icy - ir, icx + ir * .85, icy + ir, outline=_mix(outer, "#000000", .5),
                       width=1, tags=tag)
    else:
        cv.create_oval(icx - ir * .85, icy - ir, icx + ir * .85, icy + ir, fill=outer, outline="", tags=tag)
        cv.create_arc(icx - ir * .7, icy - ir * .55, icx + ir * .7, icy + ir * .85, start=200, extent=140,
                      style="chord", fill=inner, outline="", tags=tag)
    pr = ir * (.28 if expr == "surprised" else .42)
    cv.create_oval(icx - pr * .8, icy - pr, icx + pr * .8, icy + pr, fill="#0b0d16", outline="", tags=tag)
    cv.create_oval(icx - ir * .55, icy - ir * .7, icx - ir * .1, icy - ir * .25, fill="#ffffff", outline="", tags=tag)
    cv.create_oval(icx + ir * .25, icy + ir * .3, icx + ir * .5, icy + ir * .55, fill="#ffffff", outline="", tags=tag)
    if getattr(cv, "hifi", False):
        cv.shade([(ox, ey - 1), (ex + s * 6, top_y), (ix, ey - half * .55 + lid * .5), (ix, ey - half * .2 + lid),
                  (ex + s * 6, top_y + half * .45), (ox, ey + 2)], "#7c6f8a", .35, 1)
    # 上眼瞼(粗、外眼角上揚;蓋住虹膜上緣)
    cv.create_polygon(_flat((ox + s * 4, ey - 4), (ex + s * 6, top_y - 3), (ix - s * 1, ey - half * .6 + lid * .5),
                            (ix + s * 2, ey - half * .45 + lid * .5 + 3), (ex + s * 6, top_y + 2), (ox, ey)),
                      smooth=True, fill=LINE, outline="", tags=tag)
    if expr in ("cold", "smirk"):                       # 半瞇:眼瞼下緣蓋住上面那段
        cv.create_polygon(_flat((ox, ey - 2), (ex + s * 6, top_y - 1), (ix, ey - half * .5 + lid * .5),
                                (ix, ey - half * .5 + lid * .5 - 4), (ex + s * 6, top_y - 6), (ox, ey - 6)),
                          smooth=True, fill=SKIN[0], outline="", tags=tag)
    cv.create_line(ix + s * 1, ey - half * .6 + lid * .5 - 5, ex + s * 6, top_y - 7, ox + s * 2, ey - 8,
                   smooth=True, fill=SKIN[2], width=1, tags=tag)          # 雙眼皮
    if not female:
        cv.create_line(ox - s * 1, ey + 3, ex + s * 8, ey + half * .8, smooth=True, fill=LINE, width=2, tags=tag)
    if female:                                          # 睫毛
        for d in (0, 5):
            cv.create_line(ox - s * d, ey - 3 - d * .4, ox + s * (7 - d), ey - 9 - d, fill=LINE, width=2, tags=tag)
    cv.create_line(ox - s * 2, ey + 4, ex, ey + half * .9 + 1, smooth=True, fill=SKIN[2], width=1, tags=tag)
    # 眉毛(細長)
    by = ey - half - 13
    inner_y = {"cold": by + 4, "smirk": by + 3, "sad": by - 6, "surprised": by - 6}.get(expr, by)
    outer_y = {"sad": by + 2, "surprised": by - 5}.get(expr, by - 3)
    thick = 2.5 if female else 5
    hair_dark = st["hair"][1]
    if not female and kind == "sharp":                  # 劍眉:眉頭粗、往眉尾上揚收尖
        outer_y -= 4
    cv.create_polygon(_flat((ix - s * 1, inner_y), (ex, (inner_y + outer_y) / 2 - 3))
                      + _sharp((ox + s * 6, outer_y))
                      + _flat((ex, (inner_y + outer_y) / 2 - 3 + thick * .8), (ix - s * 1, inner_y + thick)),
                      smooth=True, fill=hair_dark, outline="", tags=tag)


def _features(cv, st, expr, female, cx, t, tag) -> None:
    ey = t + 148
    if expr == "blush":                                 # 臉紅:粉色 + 斜線
        for s in (-1, 1):
            x = cx + s * 40
            if getattr(cv, "hifi", False):
                from .paint import ellipse_points
                cv.shade(ellipse_points(x, ey + 37, 22, 10), "#f27f92", .55, 5, smooth=False)
            else:
                cv.create_oval(x - 16, ey + 30, x + 16, ey + 44, fill="#f8b8c0", outline="", tags=tag)
            for d in (-8, -2, 4):
                cv.create_line(x + d, ey + 40, x + d + 5, ey + 33, fill="#e6808f", width=2, tags=tag)
    for s in (-1, 1):
        _eye(cv, st, expr, female, cx + s * 28, ey, s, tag)
    cv.create_line(cx + 5, t + 140, cx + 6, t + 168, cx + 2, t + 184, smooth=True, fill=SKIN[1], width=4,
                   tags=tag)                                             # 鼻樑陰影
    cv.create_line(cx + 3, t + 174, cx - 1, t + 186, cx + 5, t + 188, fill=SKIN[2], width=2, tags=tag)   # 鼻尖
    cv.create_oval(cx - 3, t + 172, cx, t + 176, fill="#ffffff", outline="", tags=tag)                  # 鼻尖亮點
    my = t + 210
    lip = "#c25b6a" if female else "#9a4a4a"
    if expr in ("smile", "blush"):
        cv.create_line(cx - 11, my - 2, cx, my + 3, cx + 11, my - 2, smooth=True, fill=lip, width=2, tags=tag)
    elif expr == "smirk":
        cv.create_line(cx - 9, my + 1, cx + 4, my, cx + 12, my - 5, smooth=True, fill=lip, width=2, tags=tag)
    elif expr == "sad":
        cv.create_line(cx - 8, my + 2, cx, my - 1, cx + 8, my + 2, smooth=True, fill=lip, width=2, tags=tag)
    elif expr == "surprised":
        cv.create_oval(cx - 5, my - 4, cx + 5, my + 5, fill="#8a3a44", outline="", tags=tag)
    else:
        cv.create_line(cx - 8, my, cx + 8, my, fill=lip, width=2, tags=tag)
    if female:                                          # 下唇:粉色 + 亮點
        cv.create_oval(cx - 7, my + 2, cx + 7, my + 8, fill="#f3a3b0", outline="", tags=tag)
        cv.create_oval(cx - 2, my + 3, cx + 2, my + 5, fill="#ffe3e8", outline="", tags=tag)
    else:
        cv.create_line(cx - 4, my + 6, cx + 4, my + 6, fill=SKIN[1], width=2, tags=tag)
    if st.get("mustache"):
        cv.create_polygon(_flat((cx - 20, my - 6), (cx, my - 11), (cx + 20, my - 6), (cx, my - 3)), smooth=True,
                          fill=st["hair"][0], outline="", tags=tag)


def _strand(cv, root, tip, w, bend, fill, tag, shade=None) -> None:
    """一束頭髮:根部寬、中段往旁邊彎、髮尾尖。"""
    (rx, ry), (tx, ty) = root, tip
    mx, my = rx + (tx - rx) * .55 + bend, ry + (ty - ry) * .55
    pts = _flat((rx - w / 2, ry), (mx - w * .42, my)) + _sharp((tx, ty)) + _flat((mx + w * .42, my), (rx + w / 2, ry))
    if getattr(cv, "hifi", False):                     # 髮根深、髮尾透一點光
        from .paint import _pairs
        y1, y2 = min(ry, ty), max(ry, ty)
        top, bot = (fill, _mix(fill, "#ffffff", .16)) if ty >= ry else (_mix(fill, "#ffffff", .16), fill)
        cv.grad_poly(_pairs(pts), top, bot, y1, y2)
        cv.create_polygon(pts, smooth=True, fill="", outline=LINE, width=1, tags=tag)
    else:
        cv.create_polygon(pts, smooth=True, fill=fill, outline=LINE, width=1, tags=tag)
    if shade:
        cv.create_line(rx, ry + 6, mx + w * .05, my, tx + (mx - tx) * .3, ty + (my - ty) * .3, smooth=True,
                       fill=shade, width=1, tags=tag)
        if not getattr(cv, "hifi", False):             # 高畫質已經有漸層與光環,不再畫刮痕似的亮線
            cv.create_line(rx - w * .22, ry + 10, rx + (mx - rx) * .5 - w * .2, ry + (my - ry) * .5, smooth=True,
                           fill=_mix(fill, "#ffffff", .25), width=2, tags=tag)   # 髮絲亮光


def _cap(cv, cx, t, fill, tag) -> None:
    pts = _flat((cx - 74, t + 104), (cx - 80, t + 50), (cx - 50, t + 4), (cx, t - 10), (cx + 50, t + 2),
                (cx + 80, t + 46), (cx + 76, t + 104), (cx + 50, t + 66), (cx, t + 54), (cx - 50, t + 66))
    if getattr(cv, "hifi", False):                     # 頭頂受光、往下變深
        from .paint import _pairs
        cv.grad_poly(_pairs(pts), _mix(fill, "#ffffff", .14), _mix(fill, "#000000", .2), t - 10, t + 100)
        cv.create_polygon(pts, smooth=True, fill="", outline=LINE, width=1, tags=tag)
    else:
        cv.create_polygon(pts, smooth=True, fill=fill, outline=LINE, width=1, tags=tag)


def _ring(cv, cx, t, light, tag) -> None:
    """天使光環:頭頂一圈亮光。"""
    if getattr(cv, "hifi", False):
        for a, b in ((-58, -18), (-8, 30), (38, 60)):  # 被髮束切斷的三段
            arc = [(cx + x, t + 30 - 14 * (1 - (x / 60) ** 2)) for x in range(a, b + 1, 4)]
            band = arc + [(x, y + 7) for x, y in reversed(arc)]
            cv.shade(band, light, .55, 1.2, smooth=False)
        return
    cv.create_line(cx - 56, t + 34, cx - 20, t + 18, cx + 24, t + 18, cx + 58, t + 32, smooth=True, fill=light,
                   width=5, capstyle="round", tags=tag)
    cv.create_line(cx - 40, t + 42, cx - 14, t + 32, smooth=True, fill=light, width=2, tags=tag)


def _front_hair(cv, st, style, female, cx, t, tag) -> None:
    base, shade, light = st["hair"]
    if style in ("sweep", "long"):
        _cap(cv, cx, t, base, tag)
        side = 300 if style == "long" else 196
        for s in (-1, 1):                               # 鬢角／長髮:蓋住耳朵垂下來
            _strand(cv, (cx + s * 62, t + 50), (cx + s * 64, t + side), 26, s * 8, base, tag, shade)
        drop = 6 if female else 0
        for root, tip, w, bend in (
                ((cx - 46, t + 26), (cx - 76, t + 132 + drop), 26, -8),
                ((cx + 34, t + 18), (cx - 58, t + 126 + drop), 34, -14),   # 斜掃過額頭的主瀏海
                ((cx + 24, t + 22), (cx - 24, t + 132 + drop), 28, -10),
                ((cx + 40, t + 24), (cx + 4, t + 122 + drop), 22, -6),
                ((cx + 50, t + 30), (cx + 34, t + 112 + drop), 20, -4),
                ((cx + 62, t + 38), (cx + 62, t + 104 + drop), 18, 2)):
            _strand(cv, root, tip, w, bend, base, tag, shade)
        _ring(cv, cx, t, light, tag)
    elif style == "part":                              # 側分:瀏海全往左掃,右邊露額頭;兩側短髮外翹
        _cap(cv, cx, t, base, tag)
        for s in (-1, 1):
            _strand(cv, (cx + s * 60, t + 52), (cx + s * 76, t + 156), 24, s * 12, base, tag, shade)
        for root, tip, w, bend in (
                ((cx - 30, t + 18), (cx - 74, t + 128), 28, -6),
                ((cx - 18, t + 14), (cx - 54, t + 134), 30, -10),
                ((cx - 14, t + 16), (cx - 28, t + 124), 26, -6),
                ((cx - 8, t + 18), (cx - 4, t + 108), 20, -8)):
            _strand(cv, root, tip, w, bend, base, tag, shade)
        for root, tip, w, bend in (((cx + 6, t + 10), (cx + 50, t + 74), 22, -8),
                                   ((cx + 26, t + 16), (cx + 68, t + 98), 22, -6),
                                   ((cx - 2, t + 12), (cx + 30, t + 66), 18, -6),     # 髮際線:往後梳的短髮
                                   ((cx + 44, t + 26), (cx + 74, t + 118), 18, -2)):
            _strand(cv, root, tip, w, bend, base, tag, shade)   # 右邊往後梳,露出額角
        _ring(cv, cx, t, light, tag)
    elif style in ("soft", "messy"):
        _cap(cv, cx, t, base, tag)
        for s in (-1, 1):
            _strand(cv, (cx + s * 60, t + 52), (cx + s * 62, t + 178), 24, s * 6, base, tag, shade)
        tips = [(-62, 122, -6), (-36, 130, -4), (-10, 126, 2), (16, 132, 4), (40, 124, 6), (62, 118, 6)]
        for k, (dx, ty, bend) in enumerate(tips):
            if style == "messy":
                ty += 10 if k % 2 else -6
                bend *= 2
            _strand(cv, (cx + dx * .6, t + 20), (cx + dx, t + ty), 26, bend, base, tag, shade)
        if style == "messy":                            # 頭頂翹起來的呆毛
            _strand(cv, (cx + 6, t + 4), (cx + 30, t - 30), 12, 10, base, tag)
            _strand(cv, (cx - 10, t + 4), (cx - 34, t - 22), 12, -8, base, tag)
        _ring(cv, cx, t, light, tag)
    elif style == "neat":
        pts = [(cx + 74, t + 120), (cx + 78, t + 58), (cx + 40, t + 16), (cx - 40, t + 16), (cx - 78, t + 58),
               (cx - 74, t + 120)]
        cv.create_polygon(_flat(*pts) + _sharp((cx - 62, t + 96), (cx - 10, t + 76), (cx + 62, t + 96)),
                          smooth=True, fill=base, outline=LINE, width=1, tags=tag)
        cv.create_line(cx - 10, t + 22, cx - 16, t + 74, fill=shade, width=2, tags=tag)
        _ring(cv, cx, t, light, tag)
    else:                                               # slick:油頭往後梳
        pts = [(cx + 72, t + 110), (cx + 76, t + 54), (cx + 40, t + 12), (cx - 40, t + 12), (cx - 76, t + 54),
               (cx - 72, t + 110)]
        cv.create_polygon(_flat(*pts) + _sharp((cx - 56, t + 72), (cx + 56, t + 72)), smooth=True, fill=base,
                          outline=LINE, width=1, tags=tag)
        for x in (-40, -10, 20, 50):
            cv.create_line(cx + x - 10, t + 68, cx + x + 6, t + 20, fill=light, width=1, tags=tag)


def _glasses(cv, cx, t, tag) -> None:
    ey = t + 148
    for s in (-1, 1):
        x = cx + s * 28
        cv.create_rectangle(x - 22, ey - 14, x + 22, ey + 14, outline="#3a3036", width=2, tags=tag)
    cv.create_line(cx - 7, ey - 6, cx + 7, ey - 6, fill="#3a3036", width=2, tags=tag)
