# -*- coding: utf-8 -*-
"""戀愛遊戲的場景背景(使用者 2026-12-08:優化畫風)。全部用 Canvas 向量圖形畫,沒有外部素材。

draw(cv, scene, tag) 用 820×520 的基準座標畫,呼叫端再整體縮放。每個場景有:漸層天空/牆面、
有透視線的地板、窗外的城市剪影或天空、光線(夕陽光束、燈光)與氣氛小物(雨絲、星星、水晶燈)。
"""
from __future__ import annotations

import math
import random

W, H = 820, 520
HORIZON = 300

SCENES = {
    "meeting": {"sky": ("#dfeaf5", "#f6f9fc"), "floor": ("#c9d3dc", "#aab6c2"), "name": "晨會室", "time": "day"},
    "corridor_dusk": {"sky": ("#f6a66a", "#fde3c6"), "floor": ("#c4a48c", "#9c7f6a"), "name": "門診走廊・傍晚",
                      "time": "dusk"},
    "oncall_night": {"sky": ("#151c35", "#2a3658"), "floor": ("#262e4a", "#1a2036"), "name": "值班室・深夜",
                     "time": "night"},
    "clinic": {"sky": ("#e3f1ee", "#f8fbfa"), "floor": ("#c4d6d1", "#a6bcb6"), "name": "門診診間", "time": "day"},
    "office": {"sky": ("#ece6dc", "#f8f5f0"), "floor": ("#bdb2a2", "#9d917f"), "name": "研究室", "time": "day"},
    "lab_rain": {"sky": ("#36404e", "#566170"), "floor": ("#2f3742", "#222831"), "name": "研究室・雨夜",
                 "time": "rain"},
    "gala": {"sky": ("#341f49", "#6e4180"), "floor": ("#2a1a3a", "#1a1026"), "name": "週年晚會", "time": "gala"},
    "rooftop_night": {"sky": ("#0b1128", "#2b3866"), "floor": ("#1c2135", "#121626"), "name": "醫院頂樓",
                      "time": "night"},
    "hall": {"sky": ("#28364f", "#46608a"), "floor": ("#6b4a3a", "#4a3226"), "name": "成果發表會", "time": "stage"},
    "street_rain": {"sky": ("#1d2533", "#3d4758"), "floor": ("#2a313d", "#1b2029"), "name": "醫院門口・大雨",
                    "time": "street"},
    "hotel_night": {"sky": ("#3a2c2a", "#5a443c"), "floor": ("#4a3a33", "#33271f"), "name": "飯店房間・夜",
                    "time": "hotel"},
    # 使用者 2026-12-09 新故事線用的場景
    "site_dusk": {"sky": ("#e9a36d", "#f7d9b8"), "floor": ("#b9ada0", "#8f8478"), "name": "施工中的照光中心・黃昏",
                  "time": "site"},
    "vending_night": {"sky": ("#10141f", "#222b3d"), "floor": ("#2b3140", "#1a1e28"), "name": "急診後門・凌晨",
                      "time": "vending"},
    "darkroom": {"sky": ("#240707", "#3a0d0d"), "floor": ("#2a0b0b", "#1a0505"), "name": "暗房",
                 "time": "darkroom"},
    "concert_hall": {"sky": ("#120f18", "#241d2e"), "floor": ("#5a3b26", "#3a2416"), "name": "空的演奏廳",
                     "time": "concert"},
    # 成熟向後日談(使用者 2026-12-09)
    "home_night": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・家裡",
                   "time": "home_night"},
    "home_morning": {"sky": ("#f3e6d8", "#fff8ef"), "floor": ("#d9c7b3", "#bfa98f"), "name": "早上・窗邊",
                     "time": "home_morning"},
    # 第二季(使用者 2026-12-09 交接):每章有工作／下班兩張手繪背景(cg_pack 的 bg_<場景>);下面的顏色只在讀不到圖時用
    "biopsy_room": {"sky": ("#e6eef0", "#f7fafa"), "floor": ("#c9d2d4", "#aab4b7"), "name": "皮膚科切片室", "time": "day"},
    "s2_bench": {"sky": ("#f0b47e", "#fbe2c4"), "floor": ("#b89a80", "#8f7562"), "name": "皮膚科門診・關燈以後",
                 "time": "dusk"},
    "s2_breakfast": {"sky": ("#f6e3c8", "#fff6ea"), "floor": ("#c9b49a", "#a8927a"), "name": "早餐店・清晨",
                     "time": "day"},
    "s2_biopsy": {"sky": ("#e9e4dc", "#f8f5f0"), "floor": ("#c4bcb0", "#a39a8d"), "name": "皮膚科切片室・下班前",
                  "time": "day"},
    "s2_dance": {"sky": ("#7d6a9a", "#e0b8a8"), "floor": ("#a06e48", "#7a5234"), "name": "舞室・晚上", "time": "dusk"},
    "s2_rehab": {"sky": ("#eef2e8", "#fbfcf8"), "floor": ("#d0cfc4", "#b2b0a4"), "name": "復健科・午休", "time": "day"},
    "s2_records": {"sky": ("#e8b57e", "#f8dcb8"), "floor": ("#9c7a5c", "#7a5c44"), "name": "二手唱片行",
                   "time": "dusk"},
    "s2_ot": {"sky": ("#efe7da", "#fbf7f0"), "floor": ("#c8baa4", "#a89a84"), "name": "職能治療工作坊",
              "time": "day"},
    "s2_market": {"sky": ("#f3ead8", "#fffaf0"), "floor": ("#cdbfa6", "#ad9f86"), "name": "週末陶藝市集",
                  "time": "day"},
    "s2_stairs": {"sky": ("#f2d6b4", "#fcefdc"), "floor": ("#c8b49a", "#a8947a"), "name": "復健科・收工後",
                  "time": "dusk"},
    "s2_river": {"sky": ("#10183a", "#3a4a78"), "floor": ("#2e3442", "#1e222c"), "name": "河堤・夜",
                 "time": "night"},
    "s2_case": {"sky": ("#efe6d6", "#fbf6ee"), "floor": ("#c6b8a2", "#a69882"), "name": "皮膚科照光室・排程桌", "time": "day"},
    "s2_planet": {"sky": ("#0a1030", "#1c2a5a"), "floor": ("#1a2040", "#10142a"), "name": "天文館・晚場",
                  "time": "night"},
    "s2_lounge": {"sky": ("#e4ddd0", "#f6f2ea"), "floor": ("#bdb3a4", "#9d9384"), "name": "整外休息室",
                  "time": "day"},
    "s2_live": {"sky": ("#2a1a12", "#5a3a24"), "floor": ("#6a4426", "#4a2e18"), "name": "小型音樂現場",
                "time": "concert"},
    "s2_station": {"sky": ("#efe8dc", "#fbf8f2"), "floor": ("#c4baa8", "#a49a88"), "name": "護理站・交班",
                   "time": "day"},
    "s2_fruit": {"sky": ("#e9a66e", "#f9dcb8"), "floor": ("#a88c70", "#86705a"), "name": "傍晚的水果攤",
                 "time": "dusk"},
    # 第二季每個人自己的家(使用者 2026-12-10 交付 bg_home_<人>);顏色同 home_night,只在讀不到圖時用
    "home_bai": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・白芷家", "time": "home_night"},
    "home_lin": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・林煦家", "time": "home_night"},
    "home_zhu": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・祝映禾家", "time": "home_night"},
    "home_xia": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・你家門口", "time": "home_night"},
    "home_su": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・蘇以寧家", "time": "home_night"},
    "home_cheng": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・程遠家", "time": "home_night"},
    "home_liao": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・廖予青家", "time": "home_night"},
    "home_gu_m": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・顧言澈家", "time": "home_night"},
    "home_mai": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・麥心瑜家", "time": "home_night"},
    "home_lu": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・陸星野家", "time": "home_night"},
    "home_fang": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・方知遙家", "time": "home_night"},
    "home_wen": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・溫弦家", "time": "home_night"},
    "home_he": {"sky": ("#0d1226", "#232a48"), "floor": ("#2a2226", "#1a1416"), "name": "夜・何映秋家", "time": "home_night"},
}
DARK = {"oncall_night", "lab_rain", "gala", "rooftop_night", "hall", "street_rain", "hotel_night", "vending_night",
        "darkroom", "concert_hall", "home_night", "s2_river", "s2_planet", "s2_live"} | {k for k in SCENES if k.startswith("home_") and k != "home_morning"}


def _mix(c1: str, c2: str, t: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b, strict=True))


def _grad(cv, x1, y1, x2, y2, top, bottom, tag, steps=24) -> None:
    if getattr(cv, "hifi", False):                   # Pillow:真的漸層,沒有色階
        cv.grad_rect(x1, y1, x2, y2, top, bottom)
        return
    for k in range(steps):
        t = k / max(1, steps - 1)
        ya = y1 + (y2 - y1) * k / steps
        yb = y1 + (y2 - y1) * (k + 1) / steps + 1
        cv.create_rectangle(x1, ya, x2, yb, fill=_mix(top, bottom, t), outline="", tags=tag)


def _glow(cv, cx, cy, rx, ry, color, tag, stipple="gray25") -> None:
    """半透明光暈。Windows 的 Tk 橢圓不吃 stipple,用多邊形畫圓才會透出底下的圖。"""
    if getattr(cv, "hifi", False):                   # Pillow:柔邊的真半透明
        cv.glow(cx, cy, rx * 1.25, ry * 1.25, color, alpha=.5 if stipple == "gray25" else .3)
        return
    pts = []
    for k in range(32):
        a = math.tau * k / 32
        pts += [cx + rx * math.cos(a), cy + ry * math.sin(a)]
    cv.create_polygon(*pts, fill=color, stipple=stipple, outline="", tags=tag)


def _floor(cv, sc, tag) -> None:
    near, far = sc["floor"][1], sc["floor"][0]
    _grad(cv, 0, HORIZON, W, H, far, near, tag, steps=14)
    line = _mix(sc["floor"][1], "#000000", .18)
    if getattr(cv, "hifi", False):                   # 高畫質:地板線淡一點,不搶角色
        line = _mix(line, sc["floor"][0], .55)
    for k in range(-8, 9):                       # 透視線(往畫面中央消失)
        cv.create_line(W / 2 + k * 18, HORIZON, W / 2 + k * 140, H, fill=line, tags=tag)
    for k, y in enumerate((318, 345, 385, 445)):
        cv.create_line(0, y, W, y, fill=_mix(line, sc["floor"][0], .3 + k * .1), tags=tag)
    cv.create_rectangle(0, HORIZON - 6, W, HORIZON, fill=_mix(sc["floor"][0], "#000000", .25), outline="", tags=tag)


def _window(cv, x, y, w, h, sky, tag, *, city=True, rng=None, lit=False) -> None:
    cv.create_rectangle(x - 6, y - 6, x + w + 6, y + h + 6, fill="#e8ecef" if not lit else "#3b4357", outline="",
                        tags=tag)
    _grad(cv, x, y, x + w, y + h, sky[0], sky[1], tag, steps=10)
    if city:
        rng = rng or random.Random(3)
        bx = x
        while bx < x + w:
            bw = rng.randint(10, 22)
            bh = rng.randint(int(h * .2), int(h * .55))
            cv.create_rectangle(bx, y + h - bh, min(bx + bw, x + w), y + h, fill="#5b6478" if not lit else "#1b2236",
                                outline="", tags=tag)
            if lit:
                for wy in range(int(y + h - bh + 5), int(y + h - 3), 8):
                    if rng.random() < .45:
                        cv.create_rectangle(bx + 3, wy, bx + 6, wy + 3, fill="#ffd98a", outline="", tags=tag)
            bx += bw + 2
    cv.create_line(x + w / 2, y, x + w / 2, y + h, fill="#c9d1d8" if not lit else "#4a5470", width=3, tags=tag)
    cv.create_line(x, y + h * .45, x + w, y + h * .45, fill="#c9d1d8" if not lit else "#4a5470", width=3, tags=tag)
    if getattr(cv, "hifi", False):                   # 玻璃反光:斜的柔光帶
        cv.shade([(x + w * .1, y), (x + w * .38, y), (x, y + h * .5), (x, y + h * .2)], "#ffffff", .22, 0,
                 smooth=False)
        cv.shade([(x + w * .55, y), (x + w * .66, y), (x + w * .3, y + h), (x + w * .19, y + h)], "#ffffff", .1,
                 0, smooth=False)
    else:
        cv.create_line(x + 8, y + 8, x + w * .35, y + h * .35, fill="#ffffff", width=2, tags=tag)


def draw(cv, scene: str, tag: str = "bg") -> None:
    sc = SCENES.get(scene, SCENES["meeting"])
    rng = random.Random(scene)
    _grad(cv, 0, 0, W, HORIZON, sc["sky"][0], sc["sky"][1], tag)
    _floor(cv, sc, tag)
    t = sc["time"]
    if scene in ("meeting", "clinic", "office"):
        for x in (50, 200):
            _window(cv, x, 70, 120, 150, ("#a9d2f2", "#e6f3fc"), tag, rng=rng)
        cv.create_rectangle(370, 85, 560, 205, fill="#ffffff", outline="#9aa7b4", width=4, tags=tag)   # 白板
        for k in range(4):
            cv.create_line(390, 110 + k * 22, 390 + rng.randint(60, 150), 110 + k * 22, fill="#90a4ae", width=2,
                           tags=tag)
        cv.create_rectangle(600, 150, 790, 300, fill="#d7ccc8" if scene == "office" else "#cfd8dc",
                            outline="#8d8d8d", tags=tag)                                                     # 櫃子
        for k in range(3):
            cv.create_line(600, 190 + k * 36, 790, 190 + k * 36, fill="#9e9e9e", tags=tag)
        cv.create_oval(520, 250, 560, 300, fill="#66bb6a", outline="", tags=tag)                         # 盆栽
        cv.create_rectangle(528, 290, 552, 310, fill="#8d6e63", outline="", tags=tag)
    elif t == "dusk":
        for k, x in enumerate(range(10, W, 140)):
            _window(cv, x, 60, 100, 170, ("#ff9e5e", "#ffd8a8"), tag, rng=random.Random(k))
        for k in range(3):
            x = 110 + k * 260
            cv.create_rectangle(x, 120, x + 60, 300, fill="#a77b5b", outline="#7a553c", width=2, tags=tag)   # 門
            cv.create_oval(x + 48, 205, x + 54, 211, fill="#ffd54f", outline="", tags=tag)
        for k in range(6):                          # 窗戶斜照在地板上的夕陽(半透明網點,看得到底下的地板)
            x = 10 + k * 140
            cv.create_polygon(x, HORIZON, x + 100, HORIZON, x + 230, H, x + 90, H, fill="#ffd9a8",
                              stipple="gray25", outline="", tags=tag)
    elif t == "night":
        for _ in range(70):
            x, y = rng.random() * W, rng.random() * 200
            r = rng.choice((1, 1, 1.5, 2))
            cv.create_oval(x - r, y - r, x + r, y + r, fill="#ffffff", outline="", tags=tag)
        cv.create_oval(640, 40, 700, 100, fill="#fff6d0", outline="", tags=tag)                          # 月亮
        cv.create_oval(655, 34, 712, 92, fill=sc["sky"][0], outline="", tags=tag)
        if scene == "rooftop_night":
            for i, x in enumerate(range(0, W, 42)):
                h = 60 + (i * 37) % 110
                cv.create_rectangle(x, HORIZON - h, x + 36, HORIZON, fill="#161c33", outline="", tags=tag)
                for wy in range(HORIZON - h + 8, HORIZON - 4, 12):
                    for wx in (x + 6, x + 18):
                        if rng.random() < .5:
                            cv.create_rectangle(wx, wy, wx + 6, wy + 5, fill="#ffd98a", outline="", tags=tag)
            cv.create_rectangle(0, HORIZON, W, HORIZON + 14, fill="#3a4060", outline="", tags=tag)       # 欄杆
            for x in range(0, W, 30):
                cv.create_line(x, HORIZON - 30, x, HORIZON, fill="#59607e", width=3, tags=tag)
            cv.create_line(0, HORIZON - 30, W, HORIZON - 30, fill="#6a7194", width=4, tags=tag)
        else:
            _window(cv, 60, 70, 150, 150, ("#0f1630", "#2b3866"), tag, rng=rng, lit=True)
            cv.create_rectangle(40, 250, 320, 300, fill="#3a4568", outline="", tags=tag)                  # 沙發
            cv.create_rectangle(40, 230, 70, 300, fill="#33405f", outline="", tags=tag)
            _glow(cv, 480, 180, 48, 48, "#ffd98a", tag)                                                # 檯燈光暈
            cv.create_oval(462, 162, 498, 198, fill="#ffe7a8", outline="", tags=tag)
            cv.create_rectangle(476, 198, 484, 260, fill="#5d6b8a", outline="", tags=tag)
    elif t == "rain":
        for x in (50, 200):
            _window(cv, x, 70, 120, 150, ("#2a3646", "#46525f"), tag, rng=rng, lit=True)
        for _ in range(140):
            x, y = rng.random() * W, rng.random() * HORIZON
            cv.create_line(x, y, x - 5, y + 16, fill="#8fa6c0", tags=tag)
        for _ in range(16):                          # 玻璃上的水珠
            x, y = 55 + rng.random() * 260, 75 + rng.random() * 140
            cv.create_oval(x, y, x + 4, y + 6, outline="#c5d6e8", tags=tag)
        cv.create_rectangle(380, 215, 480, 290, fill="#1e2a3a", outline="#7fb3ff", width=2, tags=tag)    # 螢幕
        cv.create_rectangle(386, 221, 474, 284, fill=_mix("#7fb3ff", "#1e2a3a", .6), outline="", tags=tag)
    elif t == "gala":
        for x in (140, 410, 680):
            cv.create_line(x, 0, x, 46, fill="#d9b86a", width=2, tags=tag)
            cv.create_oval(x - 40, 40, x + 40, 70, outline="#f7d77c", width=2, tags=tag)
            for k in range(9):
                cv.create_oval(x - 36 + k * 9, 66 + (k % 2) * 8, x - 30 + k * 9, 76 + (k % 2) * 8,
                               fill="#ffe9a8", outline="", tags=tag)
        for _ in range(60):
            x, y = rng.random() * W, 90 + rng.random() * 200
            r = rng.choice((1.5, 2, 3))
            cv.create_oval(x - r, y - r, x + r, y + r, fill=rng.choice(("#f7d77c", "#ffffff", "#e1bee7")), outline="",
                           tags=tag)
        for x in range(0, W, 120):                   # 布幔
            cv.create_polygon(x, 0, x + 120, 0, x + 60, 50, fill="#5a2d6e", outline="", tags=tag)
    elif t == "stage":
        cv.create_rectangle(180, 40, 640, 240, fill="#f4f6fb", outline="#c9b28a", width=5, tags=tag)
        cv.create_text(410, 120, text="研究成果發表會", font=("Microsoft JhengHei UI", 20, "bold"), fill="#41587d",
                       tags=tag)
        cv.create_line(240, 170, 580, 170, fill="#90a4ae", width=2, tags=tag)
        for k in range(3):                           # 舞台燈
            x = 180 + k * 230
            cv.create_polygon(x + 20, 0, x + 50, 0, x + 140, 300, x - 60, 300, fill="#fff3c4",
                              stipple="gray12", outline="", tags=tag)
        for x in range(20, W, 56):
            cv.create_oval(x, 330, x + 36, 362, fill="#25253a", outline="", tags=tag)
            cv.create_oval(x + 8, 316, x + 28, 336, fill="#25253a", outline="", tags=tag)
    elif t == "street":
        for i, x in enumerate(range(0, W, 64)):                          # 對街大樓
            h = 90 + (i * 53) % 120
            cv.create_rectangle(x, HORIZON - h, x + 56, HORIZON, fill="#232b3b", outline="", tags=tag)
            for wy in range(HORIZON - h + 10, HORIZON - 8, 16):
                for wx in (x + 8, x + 24, x + 40):
                    if rng.random() < .35:
                        cv.create_rectangle(wx, wy, wx + 8, wy + 7, fill="#e8c47a", outline="", tags=tag)
        cv.create_rectangle(0, 44, 300, 74, fill="#e9edf2", outline="", tags=tag)                       # 醫院門口雨遮
        cv.create_text(150, 59, text="急診・門診大樓", fill="#41587d", font=("Microsoft JhengHei UI", 11, "bold"),
                       tags=tag)
        for x in (20, 280):
            cv.create_rectangle(x - 4, 74, x + 4, HORIZON, fill="#8a96a8", outline="", tags=tag)
        cv.create_rectangle(40, 90, 260, HORIZON, fill="#cfe4f2", stipple="gray50", outline="", tags=tag)  # 自動門透出的燈光
        for x in (470, 730):                                               # 路燈與光暈
            cv.create_line(x, HORIZON, x, 120, fill="#5a6478", width=4, tags=tag)
            _glow(cv, x, 120, 50, 45, "#ffe0a0", tag)
            cv.create_oval(x - 10, 112, x + 10, 128, fill="#fff1c8", outline="", tags=tag)
            cv.create_polygon(x - 30, H, x + 30, H, x + 8, HORIZON + 10, x - 8, HORIZON + 10, fill="#ffe0a0",
                              stipple="gray12", outline="", tags=tag)       # 地上的倒影
        for _ in range(220):
            x, y = rng.random() * W, rng.random() * H
            cv.create_line(x, y, x - 6, y + 20, fill="#9fb4cc", tags=tag)
        for _ in range(14):                                                # 水窪的漣漪
            x, y = rng.random() * W, HORIZON + 30 + rng.random() * 180
            cv.create_oval(x - 14, y - 3, x + 14, y + 3, outline="#7d8ea6", tags=tag)
    elif t == "hotel":
        _window(cv, 300, 50, 220, 170, ("#0f1630", "#2b3866"), tag, rng=rng, lit=True)
        for x in (290, 516):                                               # 窗簾
            cv.create_rectangle(x, 40, x + 14, 235, fill="#8a5a4a", outline="", tags=tag)
        for x in (60, 560):                                                # 兩張床
            cv.create_rectangle(x, 230, x + 200, 250, fill="#6b4a3a", outline="", tags=tag)   # 床頭板
            cv.create_rectangle(x, 250, x + 200, 330, fill="#efe6da", outline="#b8a894", tags=tag)
            cv.create_rectangle(x + 20, 256, x + 90, 280, fill="#ffffff", outline="#d8ccbc", tags=tag)
            cv.create_rectangle(x, 292, x + 200, 330, fill="#c9a98a", outline="", tags=tag)   # 床尾巾
        cv.create_rectangle(370, 270, 450, 320, fill="#5a3f32", outline="", tags=tag)                  # 床頭櫃
        _glow(cv, 410, 236, 70, 60, "#ffcf8a", tag)                                                    # 檯燈光暈
        cv.create_polygon(392, 222, 428, 222, 438, 250, 382, 250, fill="#ffe3b0", outline="", tags=tag)
        cv.create_rectangle(407, 250, 413, 270, fill="#3a2a22", outline="", tags=tag)
    elif t == "site":                                                    # 施工中:鷹架、一扇裝好的窗、光束
        for x in range(40, W, 110):
            cv.create_rectangle(x, 40, x + 8, HORIZON, fill="#8a8f96", outline="", tags=tag)
        for y in range(70, HORIZON, 70):
            cv.create_line(0, y, W, y, fill="#9aa0a8", width=4, tags=tag)
            for x in range(40, W, 110):
                cv.create_line(x, y, x + 110, y + 70, fill="#a9aeb5", width=2, tags=tag)
        cv.create_rectangle(300, 60, 520, 230, fill="#c9c2b8", outline="", tags=tag)                 # 牆
        _window(cv, 340, 85, 140, 120, ("#ffb07a", "#ffe2c0"), tag, rng=rng)
        cv.create_polygon(340, 205, 480, 205, 640, H, 260, H, fill="#ffd9a8", stipple="gray25", outline="",
                          tags=tag)                                                                  # 窗光落到地上
        for k in range(5):                                                                           # 堆著的建材
            cv.create_rectangle(620 + k * 6, 260 - k * 10, 780 - k * 6, 270 - k * 10, fill="#cdb79a",
                                outline="#9c8668", tags=tag)
        cv.create_rectangle(70, 250, 150, 300, fill="#7d8792", outline="", tags=tag)                  # 水泥袋
    elif t == "vending":                                                 # 急診後門:販賣機的光、台階、紅色指示燈
        cv.create_rectangle(0, 60, W, HORIZON, fill="#1d2330", outline="", tags=tag)
        cv.create_rectangle(80, 120, 230, HORIZON, fill="#2c3446", outline="#4a5570", width=2, tags=tag)   # 鐵門
        cv.create_rectangle(110, 90, 200, 112, fill="#c62828", outline="", tags=tag)
        cv.create_text(155, 101, text="急診", fill="#ffffff", font=("Microsoft JhengHei UI", 10, "bold"), tags=tag)
        cv.create_rectangle(470, 100, 600, HORIZON, fill="#d9dde6", outline="#9aa3b5", width=2, tags=tag)  # 販賣機
        cv.create_rectangle(482, 112, 588, 230, fill="#f6f8ff", outline="", tags=tag)
        for r in range(4):
            for c in range(4):
                lit = (r, c) == (2, 1)
                cv.create_rectangle(488 + c * 25, 118 + r * 27, 508 + c * 25, 140 + r * 27,
                                    fill="#ffb74d" if lit else "#9fa8bf", outline="", tags=tag)
        _glow(cv, 535, 180, 120, 110, "#cfe0ff", tag)
        for k in range(3):                                                                           # 台階
            cv.create_rectangle(240 + k * 20, HORIZON - 14 + k * 14, 440 - k * 20, HORIZON + k * 14,
                                fill="#3a4152", outline="#4c5468", tags=tag)
        cv.create_line(0, 70, W, 70, fill="#2a3142", width=6, tags=tag)
    elif t == "darkroom":                                                # 暗房:紅燈、晾著的相紙、水槽
        _glow(cv, 410, 60, 150, 90, "#ff3b2f", tag, stipple="gray50")
        cv.create_oval(395, 45, 425, 75, fill="#ff5a4a", outline="", tags=tag)
        cv.create_line(60, 110, 760, 110, fill="#5a1a1a", width=2, tags=tag)                         # 晾相紙的線
        for k, x in enumerate(range(90, 740, 90)):
            cv.create_rectangle(x, 116, x + 60, 196, fill="#e8c9c2" if k % 3 else "#d6b2aa", outline="#7a2a2a",
                                tags=tag)
            cv.create_rectangle(x + 26, 106, x + 34, 120, fill="#2a0a0a", outline="", tags=tag)       # 夾子
        cv.create_rectangle(120, 250, 700, HORIZON + 10, fill="#3a1212", outline="#5a1c1c", width=2, tags=tag)   # 水槽
        for k in range(3):
            cv.create_rectangle(160 + k * 180, 258, 300 + k * 180, 292, fill="#4a1a1a", outline="#6a2a2a", tags=tag)
    elif t == "concert":                                                 # 空的演奏廳:一盞舞台燈、一張椅子、譜架
        cv.create_rectangle(0, 0, W, 60, fill="#2a1f33", outline="", tags=tag)
        for x in range(0, W, 60):                                                                    # 牆面的木條
            cv.create_line(x, 60, x, HORIZON, fill="#2e2538", width=2, tags=tag)
        cv.create_polygon(360, 0, 460, 0, 600, HORIZON + 40, 220, HORIZON + 40, fill="#fff1c8",
                          stipple="gray25", outline="", tags=tag)                                    # 舞台燈
        cv.create_rectangle(160, HORIZON - 20, 660, HORIZON + 30, fill="#6b4a33", outline="#8a6446", tags=tag)   # 舞台
        cv.create_rectangle(395, 230, 425, 270, fill="#3a2a22", outline="", tags=tag)                 # 椅子
        cv.create_line(470, 200, 470, 280, fill="#2a2a2a", width=3, tags=tag)                         # 譜架
        cv.create_polygon(445, 190, 495, 190, 490, 220, 450, 220, fill="#2a2a2a", outline="", tags=tag)
        for row in range(3):                                                                         # 觀眾席
            for x in range(20 + row * 10, W, 52):
                cv.create_rectangle(x, 340 + row * 40, x + 40, 360 + row * 40, fill="#5a1e2a", outline="#3a121c",
                                    tags=tag)
    elif t == "home_night":                                              # 夜裡的家:落地窗外的城市、窗簾、立燈、沙發
        _window(cv, 250, 30, 330, 230, ("#0b1026", "#26305a"), tag, rng=rng, lit=True)
        for x in (226, 580):                                               # 拉到一半的窗簾
            cv.create_rectangle(x, 20, x + 26, HORIZON, fill="#4a2f3a", outline="", tags=tag)
        cv.create_line(200, 18, 630, 18, fill="#2a2030", width=4, tags=tag)
        _glow(cv, 120, 150, 90, 80, "#ffc77a", tag)                        # 立燈的光暈
        cv.create_polygon(98, 120, 142, 120, 152, 158, 88, 158, fill="#ffdca0", outline="", tags=tag)
        cv.create_line(120, 158, 120, HORIZON + 30, fill="#2a2228", width=4, tags=tag)
        cv.create_rectangle(560, 250, 800, 310, fill="#3a2a33", outline="", tags=tag)              # 沙發
        cv.create_rectangle(560, 222, 800, 252, fill="#33242c", outline="", tags=tag)
        cv.create_rectangle(600, 236, 660, 262, fill="#6a4a58", outline="", tags=tag)              # 抱枕
        cv.create_polygon(250, 300, 580, 300, 700, H, 140, H, fill="#2a3a6a", stipple="gray25", outline="",
                          tags=tag)                                                              # 窗光落在地上
    elif t == "home_morning":                                            # 早上:白紗窗簾、斜進來的光、窗邊的杯子
        _window(cv, 220, 30, 380, 240, ("#cfe6f7", "#fff4e2"), tag, city=False, rng=rng)
        for k, x in enumerate(range(200, 640, 48)):                        # 白紗
            cv.create_rectangle(x, 22, x + 30, HORIZON, fill="#fffaf2", stipple="gray50" if k % 2 else "gray25",
                                outline="", tags=tag)
        for k in range(4):                                                 # 斜照的光束
            x = 240 + k * 95
            cv.create_polygon(x, 40, x + 50, 40, x + 220, H, x + 120, H, fill="#fff1d0", stipple="gray25",
                              outline="", tags=tag)
        cv.create_rectangle(640, 250, 760, 262, fill="#b08a68", outline="", tags=tag)              # 窗邊小桌
        cv.create_rectangle(690, 262, 700, 320, fill="#9a7656", outline="", tags=tag)
        cv.create_rectangle(660, 230, 680, 250, fill="#ffffff", outline="#c9b8a8", tags=tag)       # 兩個杯子
        cv.create_rectangle(708, 232, 726, 250, fill="#f4c7c7", outline="#c9a8a8", tags=tag)
        cv.create_oval(80, 230, 150, 300, fill="#7cb87c", outline="", tags=tag)                    # 盆栽
        cv.create_rectangle(98, 290, 132, 320, fill="#c9a27a", outline="", tags=tag)
    if getattr(cv, "hifi", False):
        _finish(cv, scene, t)
    cv.create_text(12, 12, anchor="nw", text=sc["name"], font=("Microsoft JhengHei UI", 9),
                   fill="#ffffff" if scene in DARK else "#556", tags=tag)


def _finish(cv, scene: str, t: str) -> None:
    """高畫質的後製:背景微微失焦(角色比較跳出來)、亮處暈光、四角壓暗。"""
    cv.blur_region(0, 0, W, H, .9)
    if scene in DARK:
        cv.bloom(threshold=200, alpha=.6, radius=9)
    elif t == "dusk":
        cv.glow(W * .5, 40, W * .7, 160, "#ffb070", alpha=.35)           # 夕陽從窗外暈進來
    else:
        cv.glow(W * .3, 60, W * .5, 140, "#ffffff", alpha=.25)           # 白天的窗光
    cv.vignette(.42 if scene in DARK else .22)
