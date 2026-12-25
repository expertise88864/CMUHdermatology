# -*- coding: utf-8 -*-
"""踩地雷視窗(tkinter)。從主程式「休閒模式」分頁開啟。

操作和 Windows 踩地雷一樣:左鍵開格、右鍵插旗、在已開的數字上按左鍵/右鍵/中鍵 = 展開周圍、
F2 或點中間的小蟎 = 新局。「保證不用猜」的盤面在背景執行緒產生,不卡主程式。
"""
from __future__ import annotations

import logging
import math
import random
import threading
import time
from datetime import date
from typing import Any, Optional

from .. import cardart, game_art, game_table
from .. import ui_theme as theme
from ..game_saves import Resumable
from . import engine, records, solver

FONT = "Microsoft JhengHei UI"
CS = 24                      # 方格邊長(100% 縮放、z=1 時;實際 × self.z,見 _fit)
HEX_S = 13                   # 六角形外接圓半徑
PAD = 6
SMALL_BOARD = 430             # 格子少的盤面至少畫這麼高
ZOOM_DEFAULT = 1.3           # 預設比原本大 30%(使用者 2026-12-08:棋盤太小)
DAILY = "daily"
NUM_COLORS = ("", "#2566a8", "#2f7d46", "#c4372e", "#3d3a8c", "#8a2f22", "#14808a", "#2b3036",
              "#6f7880", "#7b1fa2", "#8e24aa", "#9c27b0", "#ab47bc", "#ba68c8", "#6a1b9a", "#4a148c",
              "#311b92")
THEMES = {
    "classic": {"name": "經典", "hidden": "#a9c0cf", "edge": "#7f98a8", "open": "#f3f6f8",
                "boom": "#f0a39b", "bg": "#d9e2e8"},
    "mite": {"name": "小蟎", "hidden": "#efc0a6", "edge": "#c99a83", "open": "#fff6f0",
             "boom": "#ff9aa8", "bg": "#f7e3d8"},
}


def _crop(sp) -> "object":
    """把小蟎圖裁到只剩有顏色的範圍。"""
    from ..desk_pet.sprites import Sprite
    xs = [i % sp.w for i, c in enumerate(sp.px) if c]
    ys = [i // sp.w for i, c in enumerate(sp.px) if c]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    px = [sp.px[y * sp.w + x] for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    return Sprite(x1 - x0 + 1, y1 - y0 + 1, px)


class MinesweeperWindow(Resumable):
    game_id = "minesweeper"

    def __init__(self, root, *, stats_path: str, today=date.today) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.root = root
        self.stats_path = stats_path
        self._today = today
        self.stats, self._can_save = records.load(stats_path)
        prefs = self.stats.get("prefs") if isinstance(self.stats.get("prefs"), dict) else {}
        self.win = tk.Toplevel(root)
        self.win.title("踩地雷")
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.minsize(360, 320)               # 視窗不會小到看不到棋盤(外審第 3 輪)
        # 主程式是 DPI 感知:畫布座標是實際像素 → 乘上螢幕縮放;可以拉大視窗或全螢幕(F11)
        self.kd = game_table.screen_scale(self.win)
        self.z = self.kd * ZOOM_DEFAULT
        self.ox = self.oy = 0.0
        self.board: engine.Board = engine.Board("classic", 9, 9, 10)   # new_game 會換成真正的盤面
        self.items: list = []
        self.started_at: Optional[float] = None
        self.ended_secs: Optional[float] = None
        self._paused_at: Optional[float] = None  # 收起來的時候;計時停在這裡
        self.hinted = False
        self.generating = False
        self._gen_id = 0                  # 每一次產生盤面一個編號;新局會讓舊的作廢
        self.daily_day = ""
        self._timer_id = None
        self._poll_id = None
        self._press_cell: Optional[int] = None
        self._lit: Optional[int] = None          # 滑鼠指到、還沒翻開的格子
        self._imgs: dict = {}
        self.no_guess_ok = True
        self._playing = ("classic", "easy", True)  # 這一局的玩法、大小、保證不用猜(視窗關掉時選單已經讀不到)

        mode_names = [m.name for m in engine.MODES] + ["每日挑戰"]
        self.mode_ids = [m.id for m in engine.MODES] + [DAILY]
        diff_names = [d[1] for d in engine.DIFFICULTIES] + ["自訂"]
        self.diff_ids = [d[0] for d in engine.DIFFICULTIES] + ["custom"]
        top = ttk.Frame(self.win, padding=(8, 6))
        top.pack(fill="x")
        ttk.Label(top, text="玩法").grid(row=0, column=0, sticky="w")
        self.mode_box = ttk.Combobox(top, values=mode_names, state="readonly", width=8)
        self.mode_box.grid(row=0, column=1, padx=(4, 10))
        ttk.Label(top, text="難度").grid(row=0, column=2, sticky="w")
        self.diff_box = ttk.Combobox(top, values=diff_names, state="readonly", width=6)
        self.diff_box.grid(row=0, column=3, padx=(4, 10))
        self.no_guess = tk.BooleanVar(value=bool(prefs.get("no_guess", True)))
        ttk.Checkbutton(top, text="保證不用猜", variable=self.no_guess,
                        command=self.new_game).grid(row=0, column=4, padx=(0, 10))
        ttk.Label(top, text="外觀").grid(row=0, column=5, sticky="w")
        self.theme_box = ttk.Combobox(top, values=[t["name"] for t in THEMES.values()],
                                      state="readonly", width=5)
        self.theme_box.grid(row=0, column=6, padx=(4, 0))
        self.custom = ttk.Frame(top)
        self.custom.grid(row=1, column=0, columnspan=7, sticky="w", pady=(4, 0))
        cw, ch, cm = prefs.get("custom") or (20, 12, 40)
        self.cw, self.ch, self.cm = tk.IntVar(value=cw), tk.IntVar(value=ch), tk.IntVar(value=cm)
        for label, var, lo, hi in (("寬", self.cw, engine.MIN_W, engine.MAX_W),
                                   ("高", self.ch, engine.MIN_H, engine.MAX_H), ("地雷", self.cm, 1, 800)):
            ttk.Label(self.custom, text=label).pack(side="left")
            ttk.Spinbox(self.custom, from_=lo, to=hi, textvariable=var, width=4).pack(side="left", padx=(2, 8))
        ttk.Button(self.custom, text="套用", command=self.new_game).pack(side="left")
        ttk.Label(self.custom, text=f"（寬 {engine.MIN_W}–{engine.MAX_W}、高 {engine.MIN_H}–{engine.MAX_H}）",
                  foreground=theme.MUTED).pack(side="left", padx=6)

        bar = tk.Frame(self.win, padx=14, pady=8)
        bar.pack(fill="x")
        self.bar = bar
        left, right = tk.Frame(bar), tk.Frame(bar)
        left.pack(side="left")
        right.pack(side="right")
        self.count_lbl, self.time_lbl = (tk.Label(box, text="000", font=(FONT, 19, "bold"), fg="#263038", width=4) for box in (left, right))
        mines, seconds = (tk.Label(box, text=text, font=(FONT, 10), fg="#5f6b75") for box, text in ((left, "地雷"), (right, "秒")))
        self._captions = [left, mines, self.count_lbl, right, self.time_lbl, seconds]
        for part in (mines, self.count_lbl, self.time_lbl, seconds):
            part.pack(side="left")
        fw, fh = int(44 * self.kd), int(34 * self.kd)
        self.face = tk.Canvas(bar, width=fw, height=fh, highlightthickness=1,
                              highlightbackground="#93a1a7", cursor="hand2")
        self.face.pack()
        self.face_item = self.face.create_image(fw // 2, fh // 2)
        self.face.bind("<Button-1>", lambda _e: self.new_game())

        self.cv = tk.Canvas(self.win, highlightthickness=0, bd=0)
        self.cv.pack(fill="both", expand=True)
        for event in ("<Configure>", "<Map>"):         # 剛顯示出來時大小不會再變,只有 <Map>
            self.cv.bind(event, lambda _e: self._fit())
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Button-3>", self._right)
        self.cv.bind("<Button-2>", self._middle)
        self.cv.bind("<Motion>", lambda e: self._point(self.cell_at(e.x, e.y)))
        self.cv.bind("<Leave>", lambda _e: self._point(None))

        foot = ttk.Frame(self.win, padding=(8, 4))
        foot.pack(fill="x")
        self.msg = ttk.Label(foot, text="", foreground=theme.INK, font=(FONT, 11))
        self.msg.pack(side="left")
        ttk.Button(foot, text="收起 Esc", command=self.hide).pack(side="right")
        ttk.Button(foot, text="紀錄", command=self.show_records).pack(side="right", padx=(0, 4))
        ttk.Button(foot, text="全螢幕", command=self.toggle_fullscreen).pack(side="right", padx=4)
        ttk.Button(foot, text="提示", command=self.hint).pack(side="right", padx=4)
        self.rule = ttk.Label(self.win, text="", foreground=theme.MUTED, wraplength=int(520 * self.kd), justify="left",
                              padding=(8, 0, 8, 8))
        self.rule.pack(fill="x")
        self._bands = top, foot, self.rule

        self.mode_box.current(self._index(self.mode_ids, prefs.get("mode"), 0))
        self.diff_box.current(self._index(self.diff_ids, prefs.get("diff"), 0))
        theme_ids = list(THEMES)
        self.theme_box.current(self._index(theme_ids, prefs.get("theme"), 0))
        for box in (self.mode_box, self.diff_box):
            box.bind("<<ComboboxSelected>>", lambda _e: self.new_game())
        self.theme_box.bind("<<ComboboxSelected>>", lambda _e: self._apply_theme())
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.win.bind("<F11>", lambda _e: self.toggle_fullscreen())
        self.win.bind("<Escape>", lambda _e: self.hide())        # 有人靠近時馬上收起來；離開全螢幕按 F11
        self.new_game()

    @staticmethod
    def _index(ids, value, default) -> int:
        return ids.index(value) if value in ids else default

    # ── 設定 ──
    @property
    def mode_id(self) -> str:
        return self.mode_ids[max(0, self.mode_box.current())]

    @property
    def diff_id(self) -> str:
        return self.diff_ids[max(0, self.diff_box.current())]

    @property
    def look(self) -> dict:
        return THEMES[list(THEMES)[max(0, self.theme_box.current())]]

    def _save_prefs(self) -> None:
        self.stats["prefs"] = {"mode": self.mode_id, "diff": self.diff_id, "no_guess": bool(self.no_guess.get()),
                               "theme": list(THEMES)[max(0, self.theme_box.current())],
                               "custom": [self.cw.get(), self.ch.get(), self.cm.get()]}
        if self._can_save:
            records.save(self.stats_path, self.stats)

    # ── 新局 ──
    def new_game(self) -> None:
        self._fx().dismiss()
        self._stop_timer()
        self.generating = False
        self._gen_id += 1                 # 還在背景產生的舊盤面一律作廢
        daily = self.mode_id == DAILY
        if daily:
            self.diff_box.configure(state="disabled")
            mode, (w, h, m) = engine.MODE_BY_ID["classic"], (16, 16, 40)
        else:
            self.diff_box.configure(state="readonly")
            mode = engine.MODE_BY_ID[self.mode_id]
            if self.diff_id == "custom":
                try:
                    w, h, m = engine.clamp_custom(self.cw.get(), self.ch.get(), self.cm.get(), mode.cap)
                except Exception:  # noqa: BLE001 — Spinbox 裡打了字
                    w, h, m = 20, 12, 40
                self.cw.set(w)
                self.ch.set(h)
                self.cm.set(m)
            else:
                _id, _name, w, h, m = engine.DIFF_BY_ID[self.diff_id]
        if self.diff_id == "custom" and not daily:
            self.custom.grid()
        else:
            self.custom.grid_remove()
        # 每日挑戰的日期在開局時就定下來;跨過午夜才完成,成績仍記在這一盤的日期
        self.daily_day = self._today().isoformat() if daily else ""
        seed = engine.daily_seed(self.daily_day) if daily else None
        self.board = engine.Board(mode.id, w, h, m, seed=seed)
        self._playing = (self.mode_id, self.diff_id, bool(self.no_guess.get()))
        self.hinted = False
        self.started_at = None
        self.ended_secs = self._paused_at = None
        self.no_guess_ok = True
        self.rule.configure(text=("每日挑戰：今天每台電腦都是同一盤（中級、保證不用猜），第一次完成的時間列入紀錄。"
                                  if daily else f"{mode.name}：{mode.rule}"))
        self.msg.configure(text="")
        self._build_canvas()
        self._set_face("normal")
        self._update_counter()
        self.time_lbl.configure(text="000")
        self._save_prefs()
        if daily:   # 盤面固定、在背景產生(不卡主程式),產生好就幫你開好中間那一片
            self._generate(self.board.n // 2 + w // 2, daily_seed=seed)

    def _apply_theme(self) -> None:
        self._save_prefs()
        self._build_canvas()

    # ── 幾何 ──
    def _hex(self) -> bool:
        return self.board is not None and self.board.mode.topo == "hex"

    # 目前縮放後的尺寸(像素)
    @property
    def cs(self) -> float:
        return CS * self.z

    @property
    def hs(self) -> float:
        return HEX_S * self.z

    @property
    def pad(self) -> float:
        return PAD * self.z

    def _fs(self, pt: int) -> int:
        """字級跟著格子一起放大(字型點數本身已含螢幕縮放,所以除掉 kd)。"""
        return max(6, round(pt * self.z / self.kd / ZOOM_DEFAULT * 1.15))

    def _board_size(self, z: float) -> tuple:
        b = self.board
        if self._hex():
            hw = math.sqrt(3) * HEX_S * z
            return PAD * z * 2 + hw * b.w + hw / 2, PAD * z * 2 + HEX_S * z * 2 + (b.h - 1) * HEX_S * z * 1.5
        return PAD * z * 2 + CS * z * b.w, PAD * z * 2 + CS * z * b.h

    def _first_zoom(self) -> float:
        """視窗沒被拉過時的大小：初級只有 9×9，畫大一點才好點。"""
        tall = self._board_size(1.0)[1]
        return self.kd * min(2.0, max(ZOOM_DEFAULT, SMALL_BOARD / tall))

    def _auto_sized(self) -> bool:
        """視窗是不是還在自動大小(沒被拖拉放大、沒全螢幕/最大化)。"""
        try:
            if self.fullscreen or self.win.state() == "zoomed":
                return False
            return (abs(self.win.winfo_width() - self.win.winfo_reqwidth()) <= 2
                    and abs(self.win.winfo_height() - self.win.winfo_reqheight()) <= 2)
        except Exception:  # noqa: BLE001
            return True

    @property
    def fullscreen(self) -> bool:
        try:
            return bool(self.win.attributes("-fullscreen"))
        except Exception:  # noqa: BLE001
            return False

    def toggle_fullscreen(self, on: Optional[bool] = None) -> None:
        on = (not self.fullscreen) if on is None else on
        try:
            self.win.attributes("-fullscreen", on)
        except Exception:  # noqa: BLE001
            return
        if not on:
            self.win.geometry("")

    def _fit(self, redraw: bool = True) -> None:
        """依畫布實際大小決定格子要多大(拉大視窗、全螢幕都跟著變),並置中。"""
        if self.board is None:
            return
        bw, bh = self._board_size(1.0)
        cw, ch = self.cv.winfo_width(), self.cv.winfo_height()
        if not self.cv.winfo_ismapped() or cw < 2 or ch < 2:   # 還沒顯示出來才用預設;顯示後一律照實際大小
            z = self._first_zoom()
            cw, ch = bw * z, bh * z
        else:
            z = min(cw / bw, ch / bh)                  # 照實際比例:一定整盤放得下(外審:縮小視窗不能切掉)
        ox, oy = max(0.0, (cw - bw * z) / 2), max(0.0, (ch - bh * z) / 2)
        if (z, ox, oy) == (self.z, self.ox, self.oy):
            return
        # 點擊判斷與畫面用同一組座標:改了就一定重畫(外審:慢慢拖不能累積誤差)
        self.z, self.ox, self.oy = z, ox, oy
        if redraw:
            self._build_canvas(resize=False)

    def _center(self, i: int) -> tuple:
        b = self.board
        x, y = i % b.w, i // b.w
        ox, oy, pad = self.ox, self.oy, self.pad
        if self._hex():
            hs = self.hs
            hw = math.sqrt(3) * hs
            return ox + pad + hw / 2 + x * hw + (hw / 2 if y % 2 else 0), oy + pad + hs + y * hs * 1.5
        cs = self.cs
        return ox + pad + x * cs + cs / 2, oy + pad + y * cs + cs / 2

    def cell_at(self, px: float, py: float) -> Optional[int]:
        b = self.board
        if b is None:
            return None
        px, py = px - self.ox, py - self.oy
        pad, cs, hs = self.pad, self.cs, self.hs
        if not self._hex():
            if px < pad or py < pad:
                return None
            x, y = int((px - pad) // cs), int((py - pad) // cs)
            return y * b.w + x if 0 <= x < b.w and 0 <= y < b.h else None
        best, best_d = None, hs ** 2
        ry = int((py - pad) // (hs * 1.5))
        hw = math.sqrt(3) * hs
        for y in (ry - 1, ry, ry + 1):
            if not 0 <= y < b.h:
                continue
            rx = int((px - pad) // hw)
            for x in (rx - 1, rx, rx + 1):
                if 0 <= x < b.w:
                    cx, cy = self._center(y * b.w + x)
                    cx, cy = cx - self.ox, cy - self.oy
                    d = (cx - px) ** 2 + (cy - py) ** 2
                    if d < best_d:
                        best, best_d = y * b.w + x, d
        return best

    def _build_canvas(self, resize: bool = True) -> None:
        b = self.board
        if b is None:
            return
        th = self.look
        if resize:                                 # 新局:視窗還是自動大小才回到預設;拉大過就保留
            auto = self._auto_sized()
            W, H = self._board_size(self._first_zoom())
            self.cv.configure(width=int(W), height=int(H))
            if auto:
                self.win.geometry("")
            self._fit(redraw=False)
        self.cv.configure(bg=th["bg"])
        for part in (self.bar, self.face, *self._captions):
            part.configure(bg=th["bg"])
        name = game_table.ground(self.win, th["bg"])           # 上面的選單、下面的說明和棋盤同一個底色
        for part in self._bands:
            game_table.put_on(part, name)
        self.cv.delete("all")
        self.items = []
        self._lit = None
        self._pictures: dict = {}
        for i in range(b.n):
            cx, cy = self._center(i)
            if self._hex():
                pts = []
                for k in range(6):
                    a = math.pi / 180 * (60 * k - 30)
                    pts += [cx + (self.hs - .5) * math.cos(a), cy + (self.hs - .5) * math.sin(a)]
                shape = self.cv.create_polygon(pts, fill=th["hidden"], outline=th["edge"])
            else:
                h = self.cs / 2
                shape = self.cv.create_rectangle(cx - h + 1, cy - h + 1, cx + h - 1, cy + h - 1,
                                                 fill=th["bg"], outline=th["bg"])
            self.items.append({"shape": shape, "deco": [], "tile": None if self._hex() else self.cv.create_image(cx - self.cs / 2, cy - self.cs / 2, anchor="nw")})
        self._redraw()
        self._fx().redraw()                        # 勝負演出放回最上層(換主題、縮放時)

    def _fx(self):
        """一局結束的勝負演出(game_fx,使用者 2026-12-09);第一次用到才建立。"""
        fx = getattr(self, "_result_fx", None)
        if fx is None:
            from ..game_fx import ResultFx
            fx = self._result_fx = ResultFx(self.win, self.cv, on_again=self.new_game)
        return fx

    # ── 畫格子 ──
    def _redraw(self, cells=None) -> None:
        b = self.board
        if b is None:
            return
        for i in (range(b.n) if cells is None else cells):
            self._draw_cell(i)
        self._fx().raise_()

    def _draw_cell(self, i: int) -> None:
        b, th, it = self.board, self.look, self.items[i]
        for d in it["deco"]:
            self.cv.delete(d)
        it["deco"] = []
        cx, cy = self._center(i)
        show_mine = b.over and b.mine[i] and not (b.won and b.flags[i])
        if b.opened[i] or show_mine:
            fill = th["boom"] if i == b.exploded else th["open"]
            self._cover(i, "open", fill)
            if b.mine[i]:
                it["deco"] += self._draw_mine(cx, cy, b.mine[i])
            elif b.number(i):
                n = b.number(i)
                it["deco"].append(self.cv.create_text(cx, cy + 1, text=str(n), font=(FONT, self._fs(12), "bold"),
                                                      fill=NUM_COLORS[min(n, len(NUM_COLORS) - 1)]))
        else:
            self._cover(i, "lit" if i == self._lit else "shut", th["hidden"])
            if b.flags[i]:
                it["deco"] += self._draw_flag(cx, cy, b.flags[i])
                if b.over and not b.won and b.flags[i] != b.mine[i]:
                    d = 7 * self._u()
                    it["deco"].append(self.cv.create_line(cx - d, cy - d, cx + d, cy + d, fill="#d32f2f", width=2))
                    it["deco"].append(self.cv.create_line(cx - d, cy + d, cx + d, cy - d, fill="#d32f2f", width=2))

    def _cover(self, i: int, kind: str, colour: str) -> None:
        """一格的底：方格貼圖，六角形（或沒有 Pillow）用顏色。"""
        it = self.items[i]
        if it["tile"] is not None:
            image = self._picture(kind, colour)
            if image is not None:
                self.cv.itemconfigure(it["tile"], image=image)
                return
        self.cv.itemconfigure(it["shape"], fill=cardart._mix(colour, "#ffffff", .35) if kind == "lit" else colour, outline=self.look["edge"])

    def _picture(self, kind: str, colour: str = "") -> Any:
        """方格、旗子、地雷的圖；同一種只做一次，換大小或外觀時重做。畫不出來是 None。"""
        key = kind, colour
        if key not in self._pictures:
            try:
                from PIL import ImageTk
                size = max(6, round(self.cs))
                art = game_art.mine_mark(size, kind) if not colour else game_art.mine_cell(size, kind, colour, self.look["bg"])
                self._pictures[key] = ImageTk.PhotoImage(art, master=self.cv) if art is not None else None
            except Exception:  # noqa: BLE001 — 少了圖還是可以玩
                logging.debug("[踩地雷] 格子的圖做不出來", exc_info=True)
                self._pictures[key] = None
        return self._pictures[key]

    def _point(self, i: Optional[int]) -> None:
        """滑鼠指到的格子亮一點。"""
        b = self.board
        if i is not None and (b.over or b.opened[i] or self.generating):
            i = None
        if i != self._lit:
            before, self._lit = self._lit, i
            for cell in (before, i):
                if cell is not None and cell < b.n and not b.opened[cell] and not b.over:
                    self._cover(cell, "lit" if cell == i else "shut", self.look["hidden"])

    def _u(self) -> float:
        """裝飾圖案(旗子、地雷)的單位:原本 24 px 格子的 1 px。"""
        return self.cs / CS

    def _draw_flag(self, cx, cy, n) -> list:
        u = self._u()
        image = self._picture("flag")
        out = [self.cv.create_image(cx, cy, image=image)] if image is not None else [
               self.cv.create_line(cx - 3 * u, cy - 7 * u, cx - 3 * u, cy + 7 * u, fill="#37474f",
                                   width=max(2, round(2 * u))),
               self.cv.create_polygon(cx - 2 * u, cy - 7 * u, cx + 6 * u, cy - 3 * u, cx - 2 * u, cy + u,
                                      fill="#e53935", outline="")]
        if n > 1:
            out.append(self.cv.create_text(cx + 6 * u, cy + 5 * u, text=str(n), font=(FONT, self._fs(8), "bold"),
                                           fill="#b71c1c"))
        return out

    def _draw_mine(self, cx, cy, n) -> list:
        if list(THEMES)[max(0, self.theme_box.current())] == "mite":
            img = self._mite_img()
            out = [self.cv.create_image(cx, cy, image=img)]
        elif (image := self._picture("mine")) is not None:
            out = [self.cv.create_image(cx, cy, image=image)]
        else:
            u = self._u()
            out = [self.cv.create_oval(cx - 6 * u, cy - 6 * u, cx + 6 * u, cy + 6 * u, fill="#212121", outline="")]
            for a in range(4):
                ang = math.pi / 4 * a
                dx, dy = 9 * u * math.cos(ang), 9 * u * math.sin(ang)
                out.append(self.cv.create_line(cx - dx, cy - dy, cx + dx, cy + dy, fill="#212121",
                                               width=max(2, round(2 * u))))
            out.append(self.cv.create_oval(cx - 3 * u, cy - 3 * u, cx - u, cy - u, fill="#ffffff", outline=""))
        if n > 1:
            u = self._u()
            out.append(self.cv.create_text(cx + 7 * u, cy + 6 * u, text=str(n), font=(FONT, self._fs(8), "bold"),
                                           fill="#b71c1c"))
        return out

    def _photo(self, key, sp, scale: int, bg: str):
        import tkinter as tk
        k = (key, scale, bg)
        if k not in self._imgs:
            img = tk.PhotoImage(master=self.win, width=sp.w * scale, height=sp.h * scale)
            rows = []
            for y in range(sp.h):
                line = "{" + " ".join(c for x in range(sp.w) for c in [sp.at(x, y) or bg] * scale) + "}"
                rows += [line] * scale
            img.put(" ".join(rows))
            self._imgs[k] = img
        return self._imgs[k]

    def _mite_img(self):
        from ..desk_pet import sprites
        sp = _crop(sprites.render(sprites.Look(stage=1, variety="cream")))
        return self._photo("mite", sp, max(1, round(self._u())), self.look["open"])

    def _set_face(self, kind: str) -> None:
        from ..desk_pet import sprites
        look = {"normal": sprites.Look(stage=1), "wow": sprites.Look(stage=1, mood="wow"),
                "lost": sprites.Look(stage=1, mood="sad", sy=.8),
                "won": sprites.Look(stage=1, mood="happy", acc="shades")}[kind]
        img = self._photo(("face", look), _crop(sprites.render(look)), max(2, round(2 * self.kd)), self.look["bg"])
        self.face.itemconfigure(self.face_item, image=img)

    def _update_counter(self) -> None:
        b = self.board
        left = b.flags_left() if b is not None else 0
        self.count_lbl.configure(text=f"{left:03d}" if left >= 0 else f"-{abs(left):02d}")

    # ── 滑鼠 ──
    def _press(self, e) -> None:
        if self.generating or self.board is None or self.board.over:
            return
        self._press_cell = self.cell_at(e.x, e.y)
        if self._press_cell is not None:
            self._set_face("wow")

    def _release(self, e) -> None:
        if self._fx().click(e.x, e.y):             # 勝負演出在畫面上:先給它
            return
        b = self.board
        if self.generating or b is None or b.over:
            return
        i = self.cell_at(e.x, e.y)
        pressed, self._press_cell = self._press_cell, None
        self._set_face("normal")
        if i is None or i != pressed:
            return
        if b.opened[i]:
            self._act(b.chord(i))
        elif not b.placed and (self.no_guess.get()):
            self._generate(i)
        else:
            self._act(b.reveal(i))

    def _right(self, e) -> None:
        b = self.board
        if self.generating or b is None or b.over:
            return
        i = self.cell_at(e.x, e.y)
        if i is None:
            return
        if b.opened[i]:
            self._act(b.chord(i))
        elif b.toggle_flag(i):
            self._draw_cell(i)
            self._update_counter()

    def _middle(self, e) -> None:
        b = self.board
        i = self.cell_at(e.x, e.y)
        if b is not None and i is not None and not self.generating and not b.over and b.opened[i]:
            self._act(b.chord(i))

    def _act(self, changed: list) -> None:
        b = self.board
        if not changed:
            return
        if self.started_at is None:
            self.started_at = self._paused_at or time.monotonic()      # 排雷時就收起來了：從收起的那一刻算
            self._tick_timer()
        if b.over:
            self._finish()
        else:
            self._redraw(changed)
        self._update_counter()

    # ── 保證不用猜:背景產生 ──
    def _generate(self, first: int, daily_seed: Optional[int] = None) -> None:
        """在背景執行緒找「不用猜」的盤面。每一次有自己的編號與結果欄,新局會讓舊的作廢,
        所以重開時舊的結果不會被新局拿去用,也不會讓新局卡在「產生中」。

        每日挑戰:用當天的種子、固定試的次數(不看時間)→ 每台電腦挑到的都是同一盤。"""
        b = self.board
        self._gen_id += 1
        gid = self._gen_id
        holder: dict = {}
        self.generating = True
        daily = daily_seed is not None
        self.msg.configure(text="正在產生今天的盤面…" if daily else "正在產生保證不用猜的盤面…")
        seed = daily_seed if daily else b.rng.randrange(1 << 30)

        def work() -> None:
            try:
                if daily:
                    res = solver.no_guess_layout(b, first, max_attempts=solver.DAILY_ATTEMPTS,
                                                 rng=random.Random(seed))
                else:
                    res = solver.no_guess_layout(b, first, budget_s=5.0, rng=random.Random(seed))
            except Exception:  # noqa: BLE001
                logging.warning("[踩地雷] 產生盤面失敗", exc_info=True)
                res = (b.random_layout(first, random.Random(seed)), False)
            holder["res"] = res

        threading.Thread(target=work, name="minesweeper-gen", daemon=True).start()

        def poll() -> None:
            self._poll_id = None
            if gid != self._gen_id or b is not self.board:
                return                          # 已經開了新局:這個結果作廢
            if "res" not in holder:
                self._poll_id = self.win.after(30, poll)
                return
            layout, ok = holder["res"]
            self.generating = False
            self.no_guess_ok = ok
            b.set_layout(layout)
            if daily:
                b.reveal(first)                 # 每日挑戰幫你開好起點;計時從你第一下開始
                self._redraw()
                self.msg.configure(text="" if ok else "今天這盤找不到完全不用猜的排法，可能要猜一次。")
                if not ok:
                    self.rule.configure(text="每日挑戰：今天每台電腦都是同一盤（中級），第一次完成的時間列入紀錄。")
            else:
                self.msg.configure(text="" if ok else "這一盤找不到完全不用猜的排法，可能要猜一次。")
                self._act(b.reveal(first))

        self._poll_id = self.win.after(30, poll)

    # ── 計時 / 結束 ──
    def _elapsed(self) -> float:
        if self.ended_secs is not None:
            return self.ended_secs
        if self.started_at is None:
            return 0.0
        return (time.monotonic() if self._paused_at is None else self._paused_at) - self.started_at

    def pause_clock(self, paused: bool) -> None:
        if paused and self._paused_at is None:
            self._paused_at = time.monotonic()
        elif not paused and self._paused_at is not None:
            if self.started_at is not None:
                self.started_at += time.monotonic() - self._paused_at
            self._paused_at = None

    # ── 進度：雷在哪、開了哪些、插了哪些旗；每日挑戰自己一格 ──
    def save_slot(self) -> str:
        return f"{self.game_id}:{DAILY}" if self.daily_day else self.game_id

    def play_daily(self) -> None:
        if self.daily_day == self._today().isoformat():
            return
        self.save_progress()
        if not self.load_slot(f"{self.game_id}:{DAILY}"):
            self.mode_box.current(self.mode_ids.index(DAILY))
            self.new_game()

    def progress(self) -> Optional[dict]:
        b = self.board
        if not b.placed or b.over or self.generating or self.started_at is None:
            return None
        mode, diff, no_guess = self._playing
        return {"mode": mode, "diff": diff, "size": [b.w, b.h], "no_guess": no_guess,
                "day": self.daily_day, "mine": list(b.mine), "opened": [int(o) for o in b.opened], "flags": list(b.flags),
                "hinted": self.hinted, "secs": round(self._elapsed(), 1)}

    def progress_note(self) -> str:
        return f"{'每日挑戰' if self.daily_day else self.board.mode.name}，剩 {self.board.flags_left()} 顆"

    def restore(self, state: dict) -> None:
        day = state["day"]
        if day and day != self._today().isoformat():
            raise ValueError("不是今天的每日挑戰")
        w, h = state["size"]
        if not len(state["mine"]) == len(state["opened"]) == len(state["flags"]) == w * h:
            raise ValueError("盤面大小對不上")
        self.mode_box.current(self.mode_ids.index(state["mode"]))
        self.diff_box.current(self.diff_ids.index(state["diff"]))
        self.no_guess.set(bool(state["no_guess"]))
        if state["diff"] == "custom":
            self.cw.set(w)
            self.ch.set(h)
            self.cm.set(sum(state["mine"]))
        self.new_game()
        self._stop_timer()
        self._gen_id += 1                         # 每日挑戰會在背景重排一次:不用了
        self.generating = False
        b = engine.Board("classic" if day else state["mode"], w, h, 0)
        b.set_layout(state["mine"])
        b.opened, b.flags = [bool(o) for o in state["opened"]], list(state["flags"])
        self.board, self.daily_day, self.hinted = b, day, bool(state["hinted"])
        self.started_at = time.monotonic() - float(state["secs"])
        self.msg.configure(text="接著上次的進度。")
        self._build_canvas()
        self._update_counter()
        self._tick_timer()

    def _tick_timer(self) -> None:
        secs = min(999, int(self._elapsed()))
        self.time_lbl.configure(text=f"{secs:03d}")
        if self.board is not None and not self.board.over:
            self._timer_id = self.win.after(250, self._tick_timer)

    def _stop_timer(self) -> None:
        for attr in ("_timer_id", "_poll_id"):
            aid = getattr(self, attr)
            if aid is not None:
                try:
                    self.win.after_cancel(aid)
                except Exception:  # noqa: BLE001
                    pass
                setattr(self, attr, None)

    def _finish(self) -> None:
        b = self.board
        self.ended_secs = self._elapsed()
        self._stop_timer()
        self.time_lbl.configure(text=f"{min(999, int(self.ended_secs)):03d}")
        self._redraw()
        self._set_face("won" if b.won else "lost")
        daily = self.mode_id == DAILY
        key = records.record_key(b.mode.id, "daily" if daily else self.diff_id,
                                 bool(self.no_guess.get()) or daily)
        day = self.daily_day if daily else self._today().isoformat()
        rank = records.add_result(self.stats, key, self.ended_secs, day,
                                  won=b.won, hinted=self.hinted, daily=daily)
        if b.won:
            text = f"完成！{self.ended_secs:.1f} 秒"
            if self.hinted:
                text += "（用了提示，不列入紀錄）"
            elif daily:
                text += "，今日挑戰完成！" if rank else "（今天的成績已經記過了）"
            elif rank:
                text += f"，第 {rank} 名！"
            self.msg.configure(text=text)
        else:
            self.msg.configure(text="踩到了！點中間的小蟎再來一局")
        if self._can_save:
            records.save(self.stats_path, self.stats)
        marks = []                                 # 勝負演出(使用者 2026-12-09)
        if self.hinted:
            marks.append("提示局・不列入紀錄")
        elif b.won and daily and rank:
            marks.append("今日挑戰完成")
        elif b.won and rank == 1:
            marks.append("新紀錄！")
        elif b.won and rank:
            marks.append(f"第 {rank} 名")
        from .. import game_feats
        marks += game_feats.settle(self, "win" if b.won else "loss")
        self._fx().show("win" if b.won else "loss", title="完成！" if b.won else "踩到了！", badges=marks,
                        detail=f"用時 {self.ended_secs:.1f} 秒" if b.won else "")
        from .. import fun_events
        if not b.won:
            fun_events.emit("minesweeper", result="loss")
        else:                                      # 桌面寵物有開就一起慶祝(沒開什麼都不做)
            counted = not self.hinted                # 沒用提示就算過關(不管有沒有進前 5 名)
            fun_events.emit("minesweeper", counted=counted, record=counted and rank == 1 and not daily)

    # ── 提示 / 紀錄 ──
    def hint(self) -> None:
        b = self.board
        if b is None or b.over or self.generating:
            return
        if not b.placed:
            self.msg.configure(text="先點任何一格開始，第一下一定安全。")
            return
        i = solver.safe_hint(b)
        if i is None:
            self.msg.configure(text="現在推不出一定安全的格子，要猜了。")
            return
        self.hinted = True
        cx, cy = self._center(i)
        r = self.cv.create_oval(cx - 10, cy - 10, cx + 10, cy + 10, outline="#fbc02d", width=3)
        self.win.after(1500, lambda: self.cv.delete(r))
        self.msg.configure(text="黃色圈起來的格子一定安全（這局不列入紀錄）")

    def show_records(self) -> None:
        import tkinter as tk
        from tkinter import ttk
        d = tk.Toplevel(self.win)
        d.title("踩地雷紀錄")
        d.transient(self.win)
        d.bind("<Escape>", lambda _e: self.hide())
        box = ttk.Frame(d, padding=12)
        box.pack(fill="both", expand=True)
        st = self.stats
        ttk.Label(box, text=f"玩了 {st.get('played', 0)} 局，贏了 {st.get('won', 0)} 局",
                  font=(FONT, 11, "bold")).pack(anchor="w")
        names = {m.id: m.name for m in engine.MODES}
        diffs = {k: n for k, n, *_ in engine.DIFFICULTIES}
        diffs["custom"] = "自訂"
        rows = sorted(st.get("best", {}).items())
        if not rows:
            ttk.Label(box, text="還沒有紀錄。贏一局就會出現在這裡（用提示的那局不算）。",
                      foreground=theme.MUTED).pack(anchor="w", pady=4)
        for key, best in rows:
            mode, diff, ng = (key.split("|") + ["", "", ""])[:3]
            title = f"{names.get(mode, mode)}・{diffs.get(diff, diff)}{'・不用猜' if ng == 'ng' else ''}"
            times = "　".join(f"{r['secs']:.1f}s" for r in best)
            ttk.Label(box, text=f"{title}：{times}").pack(anchor="w")
        daily = sorted(st.get("daily", {}).items())[-7:]
        if daily:
            ttk.Label(box, text="每日挑戰（最近 7 天）", font=(FONT, 10, "bold")).pack(anchor="w", pady=(8, 0))
            for day, secs in reversed(daily):
                ttk.Label(box, text=f"{day}：{secs:.1f}s").pack(anchor="w")
        ttk.Button(box, text="關閉", command=d.destroy).pack(anchor="e", pady=(8, 0))

    def exists(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except Exception:  # noqa: BLE001
            return False

    def close(self) -> None:
        self._fx().dismiss()
        self._stop_timer()
        self.generating = False
        try:
            self.win.destroy()
        except Exception:  # noqa: BLE001
            pass
