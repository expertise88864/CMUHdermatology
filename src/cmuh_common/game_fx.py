# -*- coding: utf-8 -*-
"""休閒小遊戲的結果卡：一局結束時從下面升起來，桌面留著看得見，所有小遊戲共用（使用者 2026-12-09、2026-12-27）。

  - 贏：金色獎章、中間一小把紙片，升段、破紀錄、拿到成就時多一點；輸：不變暗、不裂字、不下雨，說一件這局做得好的事
    （`game_praise`）；和局：一樣是一張卡。
  - 最後一步先讓你看清楚（延遲約半秒）；卡片 0.22 秒到位，1.4 秒後完全靜止。
  - 「再來一局」（Enter）直接開新局；「看看盤面」（或點卡片以外）收成頂端的小橫幅，點一下一樣開新局。
  - 拉霸、數織塗滿一行這種連續的事用 compact：爆一下就走，不擋操作。
  - 都看時鐘，不看格數：電腦忙的時候少畫幾格，不會變慢。Windows 關掉動畫的電腦只出現卡片。
  - 以前的整頁光芒要先算 2.5 秒以上，主程式會一起停住；現在只有卡片和紙片，不蓋整頁。
畫在畫布的實際像素座標，標籤 "fx"；宿主每次整個重畫後呼叫 redraw() 把它放回最上層。沒有 Pillow 時卡片是單色的，功能一樣。
"""
from __future__ import annotations

import logging
import math
import random
import sys
import time
from typing import Any, Callable, Optional

FONT = "Microsoft JhengHei UI"
TICK_MS = 16
RISE = .22                               # 卡片升上來的秒數
LASTS = 1.4                              # 紙片多久落完；之後靜止
PAPERS, FEW_PAPERS, MANY_PAPERS = 24, 14, 36         # 連勝；平常贏一局；升段、新紀錄、成就
REACH = 180                              # 紙片只在卡片上方左右這麼寬（底座標）：只重畫一小塊
TITLES = {"win": "勝利！", "loss": "惜敗", "draw": "和局"}
CHEER = ("差一點點，下一局扳回來。", "深呼吸，換個開局試試看。", "這局學到一招。", "運氣留給下一局。")
PAPER, EDGE, INK, SOFT, GOLD = "#fffdf8", "#d9ceb9", "#22252b", "#6d675d", "#e9bc62"
BAR = {"win": GOLD, "loss": "#8fa3b3", "draw": "#b3a78f"}
TITLE_INK = {"win": "#80520f", "loss": "#3f5261", "draw": "#54503f"}
PIECES = (GOLD, "#f4dda6", "#b3262f", "#fffdf8", "#5b8a78")


def _calm() -> bool:
    """Windows「顯示動畫」關掉了嗎。"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        on = ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)
        return not on.value
    except Exception:  # noqa: BLE001 — 問不到就照常
        return False


class ResultFx:
    """一局結束的結果卡。宿主負責：整個重畫後呼叫 redraw()；點擊先交給 click()，回 True 就不要再處理。"""

    def __init__(self, win: Any, cv: Any, *, on_again: Optional[Callable[[], None]] = None, again_text: str = "再來一局") -> None:
        self.win, self.cv = win, cv
        self.on_again = on_again
        self.again_text = again_text
        self.host: Any = getattr(on_again, "__self__", None)       # 遊戲視窗：看有沒有升段、這局哪裡打得好
        self.praise = ""
        self._known = True                         # 升段、好事查過了嗎
        self.state: Optional[str] = None           # None / "full" / "mini" / "compact"
        self.result = self.title = self.detail = ""
        self.badges: list[str] = []
        self._detail_fn: Optional[Callable[[], str]] = None
        self._look: Optional[tuple[str, Callable[[], None]]] = None
        self._compact = False
        self._jobs: list[str] = []
        self._cache: dict[str, tuple[tuple, Any]] = {}   # 每種圖只留最新的一份
        self._hits: list[tuple] = []               # (x1, y1, x2, y2, 動作) 停好之後的像素座標
        self._parts: list[dict] = []
        self._began = 0.0
        self._down = 0.0                           # 卡片還差多少才到位
        self._still = False                        # Windows 關掉了動畫：卡片一出來就在定位
        self._room = 0.0                           # 從哪裡升起來
        self.rng = random.Random()
        for key in ("<Return>", "<KP_Enter>"):
            try:
                win.bind(key, self._enter, add="+")
            except Exception:  # noqa: BLE001
                pass

    # ── 對外 ──
    @property
    def pending(self) -> bool:
        """已經排好、還沒出現（延遲半秒那段）。"""
        return self.state is None and bool(self._jobs)

    @property
    def active(self) -> bool:
        """結果卡在桌上（盤面的點擊先給它）。"""
        return self.state == "full"

    def show(self, result: str, *, title: str = "", detail: str = "", detail_fn: Optional[Callable[[], str]] = None,
             badges: Optional[list] = None, delay_ms: int = 450, compact: bool = False,
             look: Optional[tuple[str, Callable[[], None]]] = None) -> None:
        """result：win / loss / draw。detail_fn 在真的出現時才取（遊戲通常在記戰績之後才寫結果文字）。"""
        self.dismiss()
        self.result = result if result in TITLES else "draw"
        self.title = title or TITLES[self.result]
        self.detail, self._detail_fn = detail, detail_fn
        self.badges = [b for b in (badges or []) if b]
        self._compact = compact
        self._look = look                           # （按鈕文字, 動作）：取代「看看盤面」
        self._known = compact
        if delay_ms >= 200 and not compact:         # 趁你還在看最後一步，分兩次先查戰績、把字型和卡片備好，出來時就不頓
            self._after(delay_ms // 3, self._learn)
            self._after(delay_ms * 2 // 3, self._rehearse)
        self._after(max(0, delay_ms), self._start)

    def minimize(self) -> None:
        if self.state == "full":
            self._stop()
            self.state = "mini"
            self.redraw()

    def _look_back(self) -> None:
        self.minimize()
        if self._look:
            self._look[1]()

    def dismiss(self) -> None:
        self._stop()
        self.state = None
        self._clear()

    def again(self) -> None:
        self.dismiss()
        if self.on_again is not None:
            self.on_again()

    def click(self, x: float, y: float) -> bool:
        """畫布像素座標的點擊。結果卡在桌上時一律吃掉（點卡片以外 = 看看盤面）；小橫幅只吃點在上面的。"""
        if self.state is None or self.state == "compact":
            return False
        for x1, y1, x2, y2, act in self._hits:
            if x1 <= x <= x2 and y1 <= y <= y2:
                act()
                return True
        if self.state == "full":
            self.minimize()
            return True
        return False

    def redraw(self) -> None:
        """宿主整個重畫（刪掉所有圖）之後呼叫：把目前的樣子畫回最上層。"""
        self._clear()
        if self.state is None:
            return
        try:
            if self.state == "mini":
                self._draw_mini()
            else:
                for p in self._parts:
                    p["item"] = None
                self._draw_parts()
                self._draw_card() if self.state == "full" else self._draw_pop()
        except Exception:  # noqa: BLE001 — 結果卡壞掉不能卡住遊戲
            logging.warning("[小遊戲結果卡] 畫不出來", exc_info=True)
        self.raise_()

    def raise_(self) -> None:
        try:
            self.cv.tag_raise("fx")
        except Exception:  # noqa: BLE001
            pass

    # ── 流程 ──
    def _start(self) -> None:
        self._learn()
        self._fill_detail()
        self.state = "compact" if self._compact else "full"
        self._began = time.monotonic()
        still = self._still = _calm()
        self._down = 0.0 if still else 1.0
        if self.result == "win" and not still:
            self._make_parts()
        self.redraw()
        self._after(TICK_MS, self._tick)

    def _learn(self) -> None:
        """有沒有升段；輸的話，這局哪件事做得好。一局只查一次。"""
        if self._known:
            return
        self._known, self.praise = True, ""
        for size, bold in ((30, True), (12.5, True), (12.5, False), (13.5, False)):       # 字型第一次用要載入
            self.cv.delete(self.cv.create_text(0, -999, text=f"{self.title}（Enter）", font=self._font(size, bold)))
        if self.result == "win":
            self._photo("medal", _medal, max(24, round(52 * self._u())))
        if self.host is None:
            return
        from . import game_feats, game_praise
        if rank := game_feats.risen(self.host):
            self.badges.insert(0, rank)
        if self.result == "loss":
            self.praise = game_praise.said(self.host)

    def _fill_detail(self) -> None:
        if self._detail_fn is not None:
            try:
                self.detail = self._detail_fn() or self.detail
            except Exception:  # noqa: BLE001
                pass
        if not self.detail and not self.praise and self.result == "loss":
            self.detail = self.rng.choice(CHEER)

    def _rehearse(self) -> None:
        """先排一次卡片再拿掉：紙和字型都進了快取，真的出現時只剩下擺上去。"""
        self._fill_detail()
        self._draw_card()
        self._clear()

    def _tick(self) -> None:
        if self.state not in ("full", "compact"):
            return
        t = time.monotonic() - self._began
        try:
            self._rise(t)
            if self._parts:
                self._move_parts(t)
        except Exception:  # noqa: BLE001 — 宿主把畫布關了之類
            return
        if t < LASTS:
            self._after(TICK_MS if self._parts or self._down else 100, self._tick)
            return
        for p in self._parts:
            if p["item"]:
                self.cv.delete(p["item"])
        self._parts = []
        if self.state == "compact":
            self.dismiss()

    def _after(self, ms: int, fn: Callable[[], None]) -> None:
        holder: list = []

        def run() -> None:
            if holder and holder[0] in self._jobs:
                self._jobs.remove(holder[0])
            try:
                fn()
            except Exception:  # noqa: BLE001
                logging.warning("[小遊戲結果卡] 動畫錯誤", exc_info=True)
        try:
            holder.append(self.win.after(ms, run))
            self._jobs.append(holder[0])
        except Exception:  # noqa: BLE001 — 視窗已經關了
            pass

    def _stop(self) -> None:
        for j in self._jobs:
            try:
                self.win.after_cancel(j)
            except Exception:  # noqa: BLE001
                pass
        self._jobs = []
        self._parts = []
        self._down = 0.0

    def _clear(self) -> None:
        try:
            self.cv.delete("fx")
        except Exception:  # noqa: BLE001
            pass
        self._hits = []

    def _enter(self, _e: Any = None) -> None:
        if self.state == "full":
            self.again()

    # ── 尺寸 ──
    def _size(self) -> tuple[int, int]:
        cv = self.cv
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 2 or h < 2:
            w, h = int(cv.cget("width")), int(cv.cget("height"))
        return max(2, w), max(2, h)

    def _u(self) -> float:
        w, h = self._size()
        return max(.55, min(w / 960, h / 640))

    def _font(self, base: float, bold: bool = False) -> tuple:
        """字型。畫布是實際像素，點數再除掉螢幕縮放。"""
        try:
            k = max(1.0, float(self.win.tk.call("tk", "scaling")) / (96 / 72))
        except Exception:  # noqa: BLE001
            k = 1.0
        return (FONT, max(8, round(base * self._u() / k)), *(("bold",) if bold else ()))

    def _text_w(self, text: str, font: tuple) -> float:
        """文字實際寬度（像素）：小畫布上字級有下限，用估的會超出按鈕。"""
        try:
            import tkinter.font as tkfont
            return float(tkfont.Font(root=self.cv, family=font[0], size=font[1], weight="bold" if "bold" in font[2:] else "normal").measure(text))
        except Exception:  # noqa: BLE001
            return len(text) * font[1] * 1.6

    # ── 結果卡 ──
    def _draw_card(self) -> None:
        cv, tags = self.cv, ("fx", "fx_card")
        w, h = self._size()
        u, cx, pad = self._u(), w / 2, 20 * self._u()
        again = "再挑戰" if self.result == "loss" and self.again_text == "再來一局" else self.again_text
        labels = (f"{again}（Enter）", self._look[0] if self._look else "看看盤面")
        small = self._font(12.5, True)
        wides = [max(130 * u, self._text_w(t, small) + 34 * u) for t in labels]
        need = max(sum(wides) + 12 * u, self._text_w(self.title, self._font(30, True)) + (84 * u if self.result == "win" else 0), 340 * u)
        wide = min(w - 10, need + pad * 2)
        medal = self._photo("medal", _medal, max(24, round(52 * u))) if self.result == "win" else None
        y = pad + 4 * u
        title = cv.create_text(cx + (30 * u if medal else 0), y, text=self.title, fill=TITLE_INK[self.result], font=self._font(30, True), anchor="n", tags=tags)
        x1, y1, _x2, y2 = cv.bbox(title)
        if medal:
            cv.create_image(x1 - 10 * u, (y1 + y2) / 2, image=medal, anchor="e", tags=tags)
        y = y2 + 6 * u
        if self.badges:
            y = self._draw_badges(cx, y, u, wide - pad * 2, tags)
        if self.detail:
            item = cv.create_text(cx, y, text=self.detail, fill=SOFT, width=wide - pad * 2, justify="center", font=self._font(12.5), anchor="n", tags=tags)
            y = cv.bbox(item)[3] + 6 * u
        if self.praise:
            item = cv.create_text(cx, y, text=self.praise, fill=INK, width=wide - pad * 2, justify="center", font=self._font(13.5), anchor="n", tags=tags)
            y = cv.bbox(item)[3] + 6 * u
        y += 8 * u
        tall = y + 40 * u + pad
        top = max(4.0, h * .97 - tall)
        x = cx - (sum(wides) + 12 * u) / 2
        for label, one, act, fill in zip(labels, wides, (self.again, self._look_back), (GOLD, PAPER), strict=True):
            self._pill(x, y, x + one, y + 40 * u, fill, "#b98a35" if fill == GOLD else EDGE, tags)
            cv.create_text(x + one / 2, y + 20 * u, text=label, fill=INK, font=small, tags=tags)
            self._hits.append((x, y + top, x + one, y + top + 40 * u, act))
            x += one + 12 * u
        margin = round(18 * u)
        sheet = self._photo("sheet", _sheet, round(wide), round(tall), margin, max(4, round(10 * u)), BAR[self.result])
        if sheet is not None:
            back = cv.create_image(cx - wide / 2 - margin, -margin, image=sheet, anchor="nw", tags=tags)
        else:
            back = cv.create_rectangle(cx - wide / 2, 0, cx + wide / 2, tall, fill=PAPER, outline=EDGE, tags=tags)
        cv.tag_lower(back, "fx_card")
        self._room = h - top + margin
        cv.move("fx_card", 0, top + self._room * self._down)

    def _draw_badges(self, cx: float, y: float, u: float, room: float, tags: tuple) -> float:
        """一排放不下就換下一排。"""
        font, gap = self._font(10.5, True), 8 * u
        rows: list[list[tuple[str, float]]] = [[]]
        for text in self.badges:
            one = self._text_w(text, font) + 20 * u
            if rows[-1] and sum(wide + gap for _text, wide in rows[-1]) + one > room:
                rows.append([])
            rows[-1].append((text, one))
        for row in rows:
            x = cx - (sum(wide + gap for _text, wide in row) - gap) / 2
            for text, one in row:
                proud = _proud(text)
                self._pill(x, y, x + one, y + 24 * u, "#fbf0d6" if proud else "#f3eee4", GOLD if proud else EDGE, tags)
                self.cv.create_text(x + one / 2, y + 12 * u, text=text, fill="#80520f" if proud else SOFT, font=font, tags=tags)
                x += one + gap
            y += 32 * u
        return y

    def _rise(self, t: float) -> None:
        """先快後慢升到位。"""
        left = 0.0 if self._still or t >= RISE else (1 - t / RISE) ** 3
        if self.state == "full" and left != self._down:
            self.cv.move("fx_card", 0, (left - self._down) * self._room)
        self._down = left

    def _pill(self, x1: float, y1: float, x2: float, y2: float, fill: str, outline: str, tags: Any = "fx") -> None:
        r = min(9 * self._u(), (y2 - y1) / 2)
        pts: list[float] = []
        for ax, ay, begin in ((x2 - r, y1 + r, -90), (x2 - r, y2 - r, 0), (x1 + r, y2 - r, 90), (x1 + r, y1 + r, 180)):
            for k in range(5):
                a = math.radians(begin + k * 22.5)
                pts += [ax + r * math.cos(a), ay + r * math.sin(a)]
        self.cv.create_polygon(pts, fill=fill, outline=outline, tags=tags)

    # ── 收起來的小橫幅、爆一下 ──
    def _draw_mini(self) -> None:
        w, _h = self._size()
        u, font = max(.7, self._u()), self._font(11.5, True)
        text = f"{self.title}　{self.again_text} ▶"
        wide, tall = self._text_w(text, font) + 30 * u, 32 * u
        x1, y1 = w / 2 - wide / 2, 8 * u
        self._pill(x1, y1, x1 + wide, y1 + tall, PAPER, BAR[self.result])
        self.cv.create_text(w / 2, y1 + tall / 2, text=text, fill=INK, font=font, tags="fx")
        self._hits.append((x1, y1, x1 + wide, y1 + tall, self.again))

    def _draw_pop(self) -> None:
        if not self.title.strip():
            return
        w, h = self._size()
        u, font = self._u(), self._font(30, True)
        wide, y = self._text_w(self.title, font) + 56 * u, h * .42
        self._pill(w / 2 - wide / 2, y - 34 * u, w / 2 + wide / 2, y + 34 * u, PAPER, BAR[self.result])
        self.cv.create_text(w / 2, y, text=self.title, fill=TITLE_INK[self.result], font=font, tags=("fx", "fx_title"))

    # ── 紙片 ──
    def _make_parts(self) -> None:
        w, h = self._size()
        u, rng = self._u(), self.rng
        y = h * (.62 if self.state == "full" else .40)
        count = MANY_PAPERS if any("連勝" not in b for b in self.badges if _proud(b)) else PAPERS if self.badges or self._compact else FEW_PAPERS
        self._parts = [{"x": w / 2 + rng.uniform(-40, 40) * u, "y": y, "vx": rng.uniform(-REACH, REACH) * u / LASTS, "vy": -rng.uniform(260, 480) * u,
                        "spin": rng.uniform(4, 11), "a": rng.uniform(0, math.pi), "s": rng.uniform(5, 8) * u,
                        "c": PIECES[k % len(PIECES)], "item": None} for k in range(count)]

    def _quad(self, p: dict, t: float) -> list[float]:
        x, y = p["x"] + p["vx"] * t, p["y"] + p["vy"] * t + 520 * self._u() * t * t / 2
        a, s = p["a"] + p["spin"] * t * .4, p["s"] * min(1.0, (LASTS - t) / .3)        # 最後慢慢變小不見
        flat = .25 + .75 * abs(math.cos(p["spin"] * t))                               # 邊落邊翻面
        hx, hy, vx, vy = math.cos(a) * s, math.sin(a) * s, -math.sin(a) * s * .6 * flat, math.cos(a) * s * .6 * flat
        return [x - hx - vx, y - hy - vy, x + hx - vx, y + hy - vy, x + hx + vx, y + hy + vy, x - hx + vx, y - hy + vy]

    def _draw_parts(self) -> None:
        t = min(LASTS, time.monotonic() - self._began)
        for p in self._parts:
            p["item"] = self.cv.create_polygon(self._quad(p, t), fill=p["c"], outline="", tags="fx")

    def _move_parts(self, t: float) -> None:
        for p in self._parts:
            self.cv.coords(p["item"], *self._quad(p, min(LASTS, t)))

    # ── Pillow 圖 ──
    def _photo(self, key: str, make: Callable, *args: Any) -> Any:
        """Pillow 畫的圖 → PhotoImage；每種只留最新的一份。沒有 Pillow 或失敗回 None。"""
        got = self._cache.get(key)
        if got is None or got[0] != args:
            try:
                from PIL import ImageTk
                got = args, ImageTk.PhotoImage(make(*args), master=self.cv)
            except Exception:  # noqa: BLE001
                return None
            self._cache[key] = got
        return got[1]


def _proud(badge: str) -> bool:
    """值得多灑一點紙片的：連勝、新紀錄、成就、升段。"""
    return any(word in badge for word in ("連勝", "新紀錄", "成就：")) or badge.endswith("段")


def _sheet(wide: int, tall: int, margin: int, round_: int, bar: str) -> Any:
    """一張紙：上緣一條顏色、兩層影子。"""
    from PIL import Image, ImageDraw, ImageFilter
    size = wide + margin * 2, tall + margin * 2
    box = margin, margin, margin + wide - 1, margin + tall - 1
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    for drop, blur, dark in ((margin * .35, margin * .4, 80), (1, 1.5, 70)):
        shade = Image.new("L", size, 0)
        ImageDraw.Draw(shade).rounded_rectangle((box[0], box[1] + drop, box[2], box[3] + drop), round_, fill=dark)
        ink = Image.new("RGBA", size, (30, 22, 12, 255))
        ink.putalpha(shade.filter(ImageFilter.GaussianBlur(blur)))
        out = Image.alpha_composite(out, ink)
    mask = Image.new("L", (wide * 2, tall * 2), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, wide * 2 - 1, tall * 2 - 1), round_ * 2, fill=255)
    mask = mask.resize((wide, tall), Image.Resampling.LANCZOS)
    face = Image.linear_gradient("L").resize((wide, tall)).convert("RGB")
    face = Image.composite(Image.new("RGB", (wide, tall), "#f7f1e5"), Image.new("RGB", (wide, tall), PAPER), face.convert("L"))
    ImageDraw.Draw(face).rectangle((0, 0, wide, max(3, round_ // 2)), fill=bar)
    out.paste(face, (margin, margin), mask)
    return out


def _medal(side: int) -> Any:
    """金色獎章：兩條緞帶、一顆星。"""
    from PIL import Image, ImageDraw
    big = side * 4
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    c, top, r = big / 2, big * .38, big * .34
    for way in (-1, 1):
        d.polygon([(c + way * r * .15, top), (c + way * r * .85, top + r * .4), (c + way * r * 1.05, big * .97), (c + way * r * .62, big * .86), (c + way * r * .3, big * .97)], fill="#a33a3f" if way < 0 else "#b8474b")
    for grow, colour in ((1.0, "#a8772a"), (.93, "#f0c76f"), (.76, "#c9963f"), (.71, "#efc874")):
        d.ellipse((c - r * grow, top - r * grow, c + r * grow, top + r * grow), fill=colour)
    star = []
    for k in range(10):
        a, long = -math.pi / 2 + k * math.pi / 5, r * (.5 if k % 2 == 0 else .21)
        star += [(c + math.cos(a) * long, top + math.sin(a) * long)]
    d.polygon(star, fill="#fff6dc")
    return out.resize((side, side), Image.Resampling.LANCZOS)
