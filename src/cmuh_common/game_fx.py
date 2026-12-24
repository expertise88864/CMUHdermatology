# -*- coding: utf-8 -*-
"""休閒小遊戲的勝負演出(使用者 2026-12-09:勝利與失敗的畫面要顯眼、夠特別、體驗要好)。

一局結束時在遊戲畫布上蓋一層演出,所有小遊戲共用(ScaledGameWindow 的桌遊、撲克牌桌、踩地雷、五子棋):
  - 勝利:畫面壓暗、金色光芒慢慢轉、大字「彈」出來、彩帶從上面灑落、三朵煙火;連勝與新紀錄有徽章。
  - 失敗:畫面轉成冷色、大字震一下再裂開、細雨落下,配一句打氣的話。
  - 和局:紅藍兩色的光點從兩側飄向中間。
手感:
  - 最後一步先讓你看清楚(延遲約半秒才出現);動畫約三秒就停,之後是靜止畫面。
  - 「再來一局」(Enter)直接開新局;「看看盤面」(或點空白處)收成頂端的小橫幅,盤面完整露出,
    橫幅點一下一樣開新局。
  - 拉霸這種一直轉的遊戲用 compact:中獎只在畫面上爆一下、不擋操作,沒中不打擾。
  - 不發出聲音(在診間)。沒有 Pillow 時退回 Tk 的簡單版本,功能一樣。
畫在畫布的實際像素座標,標籤 "fx";宿主每次整個重畫後呼叫 redraw() 把演出放回最上層。
"""
from __future__ import annotations

import logging
import math
import random
from typing import Callable, Optional

FONT = "Microsoft JhengHei UI"
TICK_MS = 33
RAY_MAX, RAY_STEP = 900, 120             # 光芒圖最大邊長與尺寸級距:拖拉視窗時不會每個像素都重算(外審第 1 輪)
ANIM_TICKS = 95                          # 約 3 秒後停止粒子,留下靜止畫面
COMPACT_TICKS = 50
TITLES = {"win": "勝利！", "loss": "惜敗", "draw": "和局"}
CHEER = ("勝敗乃兵家常事，再來一局！", "差一點點，下一局扳回來。", "深呼吸，換個開局試試看。", "輸了這局，學到一招。")
PALETTE = {
    "win": ("#ffd54f", "#ff7043", "#ec407a", "#ab47bc", "#42a5f5", "#66bb6a", "#fff59d"),
    "loss": ("#9fb3c8", "#c5d3e0", "#7d93ab"),
    "draw": ("#ef5350", "#42a5f5", "#ffffff"),
}
ACCENT = {"win": "#ffcf40", "loss": "#8fb3d9", "draw": "#d7c4ff"}


def _font_path(bold: bool = True) -> Optional[str]:
    import os
    for name in (("msjhbd.ttc", "msjh.ttc") if bold else ("msjh.ttc",)):
        p = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        if os.path.isfile(p):
            return p
    return None


class ResultFx:
    """一局結束的演出。宿主負責:整個重畫後呼叫 redraw();點擊先交給 click(),回 True 就不要再處理。"""

    def __init__(self, win, cv, *, on_again: Optional[Callable[[], None]] = None,
                 again_text: str = "再來一局") -> None:
        self.win, self.cv = win, cv
        self.on_again = on_again
        self.again_text = again_text
        self.state: Optional[str] = None           # None / "full" / "mini" / "compact"
        self.result = ""
        self.title = ""
        self.detail = ""
        self.badges: list = []
        self._detail_fn: Optional[Callable[[], str]] = None
        self._jobs: list = []
        self._imgs: dict = {}                       # 留著 PhotoImage 參照
        self._cache: dict = {}                      # Pillow 圖快取(依大小)
        self._hits: list = []                       # (x1, y1, x2, y2, 動作) 像素座標
        self._parts: list = []                      # 粒子 dict
        self._t = 0
        self._title_item = None
        self._ray_item = None
        self._shown_at_size = (0, 0)
        self._look: Optional[tuple[str, Callable[[], None]]] = None
        self.rng = random.Random()
        for key, fn in (("<Return>", self._enter), ("<KP_Enter>", self._enter)):
            try:
                win.bind(key, fn, add="+")
            except Exception:  # noqa: BLE001
                pass

    # ── 對外 ──
    @property
    def pending(self) -> bool:
        """已經排好、還沒出現(延遲半秒那段)。"""
        return self.state is None and bool(self._jobs)

    @property
    def active(self) -> bool:
        """整頁演出中(擋住盤面的點擊)。"""
        return self.state == "full"

    def show(self, result: str, *, title: str = "", detail: str = "", detail_fn: Optional[Callable[[], str]] = None,
             badges: Optional[list] = None, delay_ms: int = 450, compact: bool = False,
             look: Optional[tuple[str, Callable[[], None]]] = None) -> None:
        """result:win / loss / draw。detail_fn 在真的出現時才取(遊戲通常在記戰績之後才寫結果文字)。"""
        self.dismiss()
        self.result = result if result in TITLES else "draw"
        self.title = title or TITLES[self.result]
        self.detail, self._detail_fn = detail, detail_fn
        self.badges = [b for b in (badges or []) if b]
        self._pending_compact = compact
        self._look = look                           # (按鈕文字, 動作)：取代「看看盤面」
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
        cb = self.on_again
        self.dismiss()
        if cb is not None:
            cb()

    def click(self, x: float, y: float) -> bool:
        """畫布像素座標的點擊。整頁演出時一律吃掉(點空白處 = 看看盤面);小橫幅只吃點在橫幅上的。"""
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
        """宿主整個重畫(刪掉所有圖)之後呼叫:把目前狀態的演出畫回最上層。"""
        self._clear()
        if self.state is None:
            return
        try:
            if self.state == "mini":
                self._draw_mini()
            else:
                self._draw_full(compact=self.state == "compact")
                for p in self._parts:
                    p["item"] = None
                self._draw_parts()
        except Exception:  # noqa: BLE001 — 演出壞掉不能卡住遊戲
            logging.warning("[小遊戲演出] 畫不出來", exc_info=True)
        self.cv.tag_raise("fx")

    def raise_(self) -> None:
        try:
            self.cv.tag_raise("fx")
        except Exception:  # noqa: BLE001
            pass

    # ── 流程 ──
    def _start(self) -> None:
        if self._detail_fn is not None:
            try:
                self.detail = self._detail_fn() or self.detail
            except Exception:  # noqa: BLE001
                pass
        if not self.detail and self.result == "loss":
            self.detail = self.rng.choice(CHEER)
        self.state = "compact" if self._pending_compact else "full"
        self._t = 0
        self._make_parts()
        self.redraw()
        self._after(TICK_MS, self._tick)

    def _tick(self) -> None:
        if self.state not in ("full", "compact"):
            return
        self._t += 1
        t = self._t
        try:
            self._animate_title(t)
            if self.state == "full" and self.result == "win" and self._ray_item is not None and t % 3 == 0:
                frames = self._imgs.get("ray_frames") or []
                if frames:
                    self.cv.itemconfigure(self._ray_item, image=frames[(t // 3) % len(frames)])
            if self.result == "win" and t in (5, 20, 38, 58):
                self._burst()
            self._move_parts()
        except Exception:  # noqa: BLE001 — 宿主把畫布關了之類
            return
        limit = COMPACT_TICKS if self.state == "compact" else ANIM_TICKS
        if t >= limit:
            if self.state == "compact":
                self.dismiss()
                return
            for p in self._parts:
                if p.get("item"):
                    self.cv.delete(p["item"])
            self._parts = []
            return
        self.raise_()
        self._after(TICK_MS, self._tick)

    def _after(self, ms: int, fn: Callable[[], None]) -> None:
        holder: list = []

        def run() -> None:
            if holder and holder[0] in self._jobs:
                self._jobs.remove(holder[0])
            try:
                fn()
            except Exception:  # noqa: BLE001
                logging.warning("[小遊戲演出] 動畫錯誤", exc_info=True)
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

    def _clear(self) -> None:
        try:
            self.cv.delete("fx")
        except Exception:  # noqa: BLE001
            pass
        self._hits = []
        self._title_item = self._ray_item = None

    def _enter(self, _e=None) -> None:
        if self.state == "full":
            self.again()

    # ── 尺寸 ──
    def _size(self) -> tuple:
        cv = self.cv
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 2 or h < 2:
            w, h = int(cv.cget("width")), int(cv.cget("height"))
        return max(2, w), max(2, h)

    def _u(self) -> float:
        w, h = self._size()
        return max(.45, min(w / 960, h / 640))

    def _fs(self, base: float) -> int:
        """字級(點數)。畫布是 DPI 感知的像素,點數再除掉螢幕縮放。"""
        try:
            k = max(1.0, float(self.win.tk.call("tk", "scaling")) / (96 / 72))
        except Exception:  # noqa: BLE001
            k = 1.0
        return max(7, round(base * self._u() / k))

    # ── 整頁演出 ──
    def _draw_full(self, *, compact: bool) -> None:
        cv = self.cv
        w, h = self._size()
        u = self._u()
        cx, cy = w / 2, h * (.40 if not compact else .42)
        if not compact:
            bg = self._photo("bg", self._backdrop, w, h, self.result)
            if bg is not None:
                cv.create_image(0, 0, image=bg, anchor="nw", tags=("fx", "fx_bg"))
            else:
                cv.create_rectangle(0, 0, w, h, fill="#000000", stipple="gray50", outline="", tags="fx")
            if self.result == "win":
                side = min(RAY_MAX, max(RAY_STEP, round(min(w, h) * 1.05 / RAY_STEP) * RAY_STEP))
                frames = self._ray_frames(side)
                if frames:
                    self._imgs["ray_frames"] = frames
                    self._ray_item = cv.create_image(cx, cy, image=frames[0], tags="fx")
        size = int(118 * u) if not compact else int(96 * u)
        if not compact:                                   # 大字到副標後面墊一條柔和的暗帶,字疊在盤面上也讀得清楚
            bh = int(size * 2.3)
            band = self._photo("band", self._band, int(w * .82), bh)
            if band is not None:
                cv.create_image(cx, cy + size * .55, image=band, tags="fx")
        img = self._photo(("title", 1.0), self._title_img, self.title, size, self.result, 1.0)
        if img is not None:
            self._title_item = cv.create_image(cx, cy, image=img, tags=("fx", "fx_title"))
        else:
            self._title_item = cv.create_text(cx, cy, text=self.title, fill=ACCENT[self.result],
                                              font=(FONT, self._fs(56), "bold"), tags=("fx", "fx_title"))
        if compact:
            return
        y = cy + size * .78
        if self.badges:
            font = (FONT, self._fs(12), "bold")
            widths = [self._text_w(b, font) + 28 * u for b in self.badges]
            x = cx - (sum(widths) + 10 * u * (len(widths) - 1)) / 2
            for b, bw1 in zip(self.badges, widths, strict=True):
                self._pill(x, y - 16 * u, x + bw1, y + 16 * u,
                           "#ff8f00" if "連勝" in b else "#e53935" if "新紀錄" in b else "#5d5d6e", "#ffffff")
                cv.create_text(x + bw1 / 2, y, text=b, fill="#ffffff", font=font, tags="fx")
                x += bw1 + 10 * u
            y += 42 * u
        if self.detail:
            cv.create_text(cx, y + 8 * u, text=self.detail, fill="#f5f0e6", width=w * .8, justify="center",
                           font=(FONT, self._fs(13)), tags="fx")
        by = h * .80
        again = "再挑戰" if self.result == "loss" and self.again_text == "再來一局" else self.again_text
        font = (FONT, self._fs(13), "bold")
        texts = (f"{again}（Enter）", self._look[0] if self._look else "看看盤面")
        bws = [max(150 * u, self._text_w(t, font) + 44 * u) for t in texts]
        gap = 24 * u
        x = cx - (bws[0] + bws[1] + gap) / 2
        self._button(x + bws[0] / 2, by, bws[0], 50 * u, texts[0], primary=True, act=self.again)
        self._button(x + bws[0] + gap + bws[1] / 2, by, bws[1], 50 * u, texts[1], primary=False, act=self._look_back)

    def _button(self, x: float, y: float, bw: float, bh: float, text: str, *, primary: bool,
                act: Callable[[], None]) -> None:
        fill = {"win": "#ffb300", "loss": "#5c8fd6", "draw": "#8e7cc3"}[self.result] if primary else "#3a3a46"
        self._pill(x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2, fill, "#ffffff" if primary else "#9a9aa8")
        self.cv.create_text(x, y, text=text, fill="#1d1300" if primary and self.result == "win" else "#ffffff",
                            font=(FONT, self._fs(13), "bold"), tags="fx")
        self._hits.append((x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2, act))

    def _text_w(self, text: str, font: tuple) -> float:
        """文字實際寬度(像素):小畫布(踩地雷)上字級有下限,用估的會超出膠囊。"""
        try:
            import tkinter.font as tkfont
            return float(tkfont.Font(root=self.cv, family=font[0], size=font[1],
                                     weight="bold" if "bold" in font[2:] else "normal").measure(text))
        except Exception:  # noqa: BLE001
            return len(text) * font[1] * 1.6

    def _pill(self, x1: float, y1: float, x2: float, y2: float, fill: str, outline: str) -> None:
        r = (y2 - y1) / 2
        pts = []
        for k in range(13):                                    # 左半圓
            a = math.pi / 2 + k * math.pi / 12
            pts += [x1 + r + r * math.cos(a), y1 + r - r * math.sin(a)]
        for k in range(13):                                    # 右半圓
            a = -math.pi / 2 + k * math.pi / 12
            pts += [x2 - r + r * math.cos(a), y1 + r - r * math.sin(a)]
        self.cv.create_polygon(pts, fill=fill, outline=outline, width=2, tags="fx")

    # ── 收起來的小橫幅 ──
    def _draw_mini(self) -> None:
        w, _h = self._size()
        u = max(.6, self._u())
        text = f"{self.title}　{self.again_text} ▶"
        bw, bh = self._text_w(text, (FONT, self._fs(12), "bold")) + 44 * u, 38 * u
        x1, y1 = w / 2 - bw / 2, 8 * u
        fill = {"win": "#ffb300", "loss": "#5c8fd6", "draw": "#8e7cc3"}[self.result]
        self._pill(x1, y1, x1 + bw, y1 + bh, fill, "#ffffff")
        self.cv.create_text(w / 2, y1 + bh / 2, text=text, fill="#1d1300" if self.result == "win" else "#ffffff",
                            font=(FONT, self._fs(12), "bold"), tags="fx")
        self._hits.append((x1, y1, x1 + bw, y1 + bh, self.again))

    # ── 標題動畫 ──
    def _animate_title(self, t: int) -> None:
        item = self._title_item
        if item is None:
            return
        if self.result == "loss":
            shake = {1: -14, 2: 12, 3: -9, 4: 7, 5: -4, 6: 2, 7: 0}
            if t in shake:
                w, h = self._size()
                cy = h * (.40 if self.state == "full" else .42)
                self.cv.coords(item, w / 2 + shake[t] * self._u(), cy)
            if t == 9:                                        # 震完才裂開
                self._swap_title(1.0, cracked=True)
            return
        pop = {1: .55, 2: .8, 3: 1.06, 4: 1.14, 5: 1.08, 6: 1.0}
        if t in pop:
            self._swap_title(pop[t])

    def _swap_title(self, scale: float, cracked: bool = False) -> None:
        u = self._u()
        size = int((118 if self.state == "full" else 96) * u)
        img = self._photo(("title", scale, cracked), self._title_img, self.title, size, self.result, scale, cracked)
        if img is not None and self._title_item is not None and self.cv.type(self._title_item) == "image":
            self.cv.itemconfigure(self._title_item, image=img)

    # ── 粒子 ──
    def _make_parts(self) -> None:
        w, h = self._size()
        u = self._u()
        rng = self.rng
        pal = PALETTE[self.result]
        self._parts = []
        if self.result == "win":
            n = 70 if self.state == "compact" else 120
            for _ in range(n):                                   # 一開始就有一半已經在畫面上
                self._parts.append({"kind": "confetti", "x": rng.uniform(0, w), "y": rng.uniform(-h * .6, h * .35),
                                    "vx": rng.uniform(-1.2, 1.2) * u, "vy": rng.uniform(4, 8) * u,
                                    "a": rng.uniform(0, math.pi), "va": rng.uniform(-.25, .25),
                                    "s": rng.uniform(5, 10) * u, "c": rng.choice(pal), "item": None})
        elif self.result == "loss":
            for _ in range(55):
                self._parts.append({"kind": "rain", "x": rng.uniform(0, w * 1.1), "y": rng.uniform(-h, 0),
                                    "vx": -1.6 * u, "vy": rng.uniform(7, 11) * u, "s": rng.uniform(10, 22) * u,
                                    "c": rng.choice(pal), "item": None})
        else:
            for k in range(40):
                left = k % 2 == 0
                self._parts.append({"kind": "dot", "x": (rng.uniform(-60, 0) if left else w + rng.uniform(0, 60)),
                                    "y": rng.uniform(h * .15, h * .7), "vx": (1 if left else -1) * rng.uniform(3, 6) * u,
                                    "vy": rng.uniform(-.6, .6) * u, "s": rng.uniform(4, 8) * u,
                                    "c": pal[0] if left else pal[1], "item": None})

    def _burst(self) -> None:
        if self.state != "full":
            return
        w, h = self._size()
        u = self._u()
        cx, cy = self.rng.uniform(w * .15, w * .85), self.rng.uniform(h * .12, h * .4)
        col = self.rng.choice(PALETTE["win"])
        for k in range(36):
            a = k * math.tau / 36
            sp = self.rng.uniform(5, 9) * u
            self._parts.append({"kind": "spark", "x": cx, "y": cy, "vx": math.cos(a) * sp, "vy": math.sin(a) * sp,
                                "s": 7 * u, "c": col, "life": 30, "item": None})

    def _draw_parts(self) -> None:
        for p in self._parts:
            self._draw_part(p)

    def _draw_part(self, p: dict) -> None:
        cv = self.cv
        if p["kind"] == "confetti":
            pts = self._quad(p)
            p["item"] = cv.create_polygon(pts, fill=p["c"], outline="", tags="fx")
        elif p["kind"] == "rain":
            p["item"] = cv.create_line(p["x"], p["y"], p["x"] + p["vx"] * 2, p["y"] + p["s"], fill=p["c"], width=2,
                                       tags="fx")
        else:
            s = p["s"]
            p["item"] = cv.create_oval(p["x"] - s, p["y"] - s, p["x"] + s, p["y"] + s, fill=p["c"], outline="",
                                       tags="fx")

    @staticmethod
    def _quad(p: dict) -> list:
        s, a = p["s"], p["a"]
        hx, hy = math.cos(a) * s, math.sin(a) * s * .45         # 轉動時看起來扁扁的
        vx, vy = -math.sin(a) * s * .5, math.cos(a) * s * .5
        x, y = p["x"], p["y"]
        return [x - hx - vx, y - hy - vy, x + hx - vx, y + hy - vy, x + hx + vx, y + hy + vy, x - hx + vx, y - hy + vy]

    def _move_parts(self) -> None:
        cv = self.cv
        w, h = self._size()
        keep = []
        for p in self._parts:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            item = p.get("item")
            if item is None or not cv.type(item):
                self._draw_part(p)
                item = p["item"]
            if p["kind"] == "confetti":
                p["a"] += p["va"]
                p["vx"] += self.rng.uniform(-.15, .15)
                if p["y"] > h + 20:
                    p["y"] = -20.0                              # 動畫時間內一直灑
                cv.coords(item, *self._quad(p))
            elif p["kind"] == "rain":
                if p["y"] > h:
                    p["y"], p["x"] = -p["s"], self.rng.uniform(0, w * 1.1)
                cv.coords(item, p["x"], p["y"], p["x"] + p["vx"] * 2, p["y"] + p["s"])
            elif p["kind"] == "spark":
                p["vy"] += .18 * self._u()
                p["life"] -= 1
                p["s"] *= .955
                if p["life"] <= 0:
                    cv.delete(item)
                    continue
                s = p["s"]
                cv.coords(item, p["x"] - s, p["y"] - s, p["x"] + s, p["y"] + s)
            else:                                                   # 和局的光點:飄到中間就慢下來
                p["vx"] *= .985
                s = p["s"]
                cv.coords(item, p["x"] - s, p["y"] - s, p["x"] + s, p["y"] + s)
            keep.append(p)
        self._parts = keep

    # ── Pillow 圖 ──
    def _photo(self, key, make, *args):
        """Pillow 畫的圖 → PhotoImage(依參數快取);沒有 Pillow 或失敗回 None。"""
        got = self._cache.get(key)                 # 每一種圖只留最新的一份(尺寸變了就換掉,記憶體不累積)
        img = got[1] if got is not None and got[0] == args else None
        if img is None:
            try:
                pil = make(*args)
                from PIL import ImageTk
                img = ImageTk.PhotoImage(pil, master=self.cv)
            except Exception:  # noqa: BLE001
                return None
            self._cache[key] = (args, img)
        self._imgs[key if not isinstance(key, tuple) else key[0]] = img
        return img

    @staticmethod
    def _backdrop(w: int, h: int, result: str):
        from PIL import Image
        center, edge = {"win": ((40, 18, 60, 135), (8, 4, 18, 215)),
                        "loss": ((22, 32, 52, 160), (4, 8, 16, 225)),
                        "draw": ((30, 30, 48, 145), (6, 6, 14, 215))}[result]
        sw, sh = 48, 32
        small = Image.new("RGBA", (sw, sh))
        data = []
        for j in range(sh):
            for i in range(sw):
                d = min(1.0, math.hypot((i - sw / 2) / (sw / 2), (j - sh / 2) / (sh / 2)) / 1.25)
                data.append(tuple(int(center[k] + (edge[k] - center[k]) * d) for k in range(4)))
        small.putdata(data)
        return small.resize((w, h), Image.Resampling.BILINEAR)

    @staticmethod
    def _band(w: int, h: int):
        """中間深、四周淡出的暗帶(RGBA)。"""
        from PIL import Image
        sw, sh = 64, 24
        small = Image.new("RGBA", (sw, sh))
        data = []
        for j in range(sh):
            for i in range(sw):
                ex = min(i, sw - 1 - i) / (sw * .22)
                ey = min(j, sh - 1 - j) / (sh * .3)
                data.append((6, 4, 12, int(120 * min(1.0, ex) * min(1.0, ey))))
        small.putdata(data)
        return small.resize((max(2, w), max(2, h)), Image.Resampling.BILINEAR)

    def _ray_frames(self, side: int) -> list:
        got = self._cache.get("rays")              # 只留目前尺寸的一組
        if got is not None and got[0] == side:
            return got[1]
        try:
            from PIL import Image, ImageDraw, ImageFilter, ImageTk
            n = 16
            big = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            d = ImageDraw.Draw(big)
            c = side / 2
            for k in range(n):
                a0, a1 = k * math.tau / n, (k + .45) * math.tau / n
                d.polygon([(c, c), (c + math.cos(a0) * c * 1.5, c + math.sin(a0) * c * 1.5),
                           (c + math.cos(a1) * c * 1.5, c + math.sin(a1) * c * 1.5)], fill=(255, 214, 90, 150))
            mask = Image.new("L", (side, side), 0)
            md = ImageDraw.Draw(mask)
            for r in range(int(c), 0, -max(1, int(c / 40))):     # 中間亮、往外淡掉
                md.ellipse((c - r, c - r, c + r, c + r), fill=int(255 * (1 - r / c) ** .8))
            alpha = Image.composite(big.getchannel("A"), Image.new("L", big.size, 0), mask)
            big.putalpha(alpha.point(lambda v: int(v * .9)))
            big = big.filter(ImageFilter.GaussianBlur(max(1, side // 220)))
            step = 360 / n / 8
            frames = [ImageTk.PhotoImage(big.rotate(-k * step, resample=Image.Resampling.BICUBIC), master=self.cv)
                      for k in range(8)]
        except Exception:  # noqa: BLE001
            frames = []
        self._cache["rays"] = (side, frames)
        return frames

    @staticmethod
    def _title_img(text: str, size: int, result: str, scale: float, cracked: bool = False):
        """大字:漸層填色、深色描邊、外發光;失敗版可以加裂痕。"""
        from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
        path = _font_path()
        px = max(12, int(size * scale))
        font = ImageFont.truetype(path, px) if path else ImageFont.load_default()
        stroke = max(2, px // 18)
        probe = ImageDraw.Draw(Image.new("L", (1, 1)))
        bx0, by0, bx1, by1 = probe.textbbox((0, 0), text, font=font, stroke_width=stroke)
        x0, y0, x1, y1 = math.floor(bx0), math.floor(by0), math.ceil(bx1), math.ceil(by1)   # 新版 Pillow 回小數
        pad = px // 3
        W, H = x1 - x0 + pad * 2, y1 - y0 + pad * 2
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).text((pad - x0, pad - y0), text, font=font, fill=255)
        outline = Image.new("L", (W, H), 0)
        ImageDraw.Draw(outline).text((pad - x0, pad - y0), text, font=font, fill=255, stroke_width=stroke,
                                     stroke_fill=255)
        top, mid, bot, edge, glow = {
            "win": ((255, 250, 205), (255, 196, 40), (214, 120, 0), (90, 40, 0), (255, 200, 60)),
            "loss": ((236, 242, 250), (170, 190, 212), (110, 130, 158), (20, 28, 44), (120, 160, 210)),
            "draw": ((255, 214, 214), (230, 210, 255), (170, 196, 255), (40, 30, 70), (200, 180, 255)),
        }[result]
        grad = Image.new("RGB", (1, H))
        for j in range(H):
            t = j / max(1, H - 1)
            a, b, tt = (top, mid, t * 2) if t < .5 else (mid, bot, (t - .5) * 2)
            grad.putpixel((0, j), tuple(int(a[k] + (b[k] - a[k]) * tt) for k in range(3)))
        grad = grad.resize((W, H))
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        halo = outline.filter(ImageFilter.GaussianBlur(max(2, px // 9)))
        img = Image.composite(Image.new("RGBA", (W, H), glow + (230,)), img, halo)
        img = Image.composite(Image.new("RGBA", (W, H), edge + (255,)), img, outline)
        img = Image.composite(grad.convert("RGBA"), img, mask)
        if result == "win":                                       # 上緣一道亮光
            shine = Image.new("L", (W, H), 0)
            ImageDraw.Draw(shine).rectangle((0, 0, W, int(H * .42)), fill=70)
            img = Image.composite(Image.new("RGBA", (W, H), (255, 255, 255, 255)), img,
                                  ImageChops.multiply(shine, mask))
        if cracked:                                               # 失敗:一道裂痕劃過字
            d = ImageDraw.Draw(img)
            pts, x = [], W * .08
            rnd = random.Random(7)
            while x < W * .92:
                pts.append((x, H * .5 + rnd.uniform(-.18, .18) * H))
                x += W * rnd.uniform(.06, .12)
            d.line(pts, fill=(15, 20, 30, 255), width=max(2, px // 22), joint="curve")
            d.line([(a + 1, b - 1) for a, b in pts], fill=(230, 238, 248, 200), width=max(1, px // 60))
        return img
