# -*- coding: utf-8 -*-
"""戀愛養成遊戲視窗(tkinter)。從主程式「休閒模式」分頁開啟。

畫面全部用 Canvas 畫(場景、角色立繪、對話框),不用任何外部圖片,沒有版權問題。
點畫面 / 空白鍵 / Enter 下一句;選項可以點或按 1–4;Esc 立刻收起視窗(老闆鍵),
再按一次分頁上的按鈕就回來。每一步自動存檔(settings/romance_save.json)。
"""
from __future__ import annotations

from typing import Optional

from . import engine, script

FONT = "Microsoft JhengHei UI"
W, H = 820, 520
BOX_TOP = 368

# ── 場景 ──
SCENES = {
    "meeting": {"sky": ("#dfeaf5", "#f6f9fc"), "floor": "#c9d3dc", "name": "晨會室"},
    "corridor_dusk": {"sky": ("#f6b67a", "#fbe0c0"), "floor": "#b99a83", "name": "門診走廊・傍晚"},
    "oncall_night": {"sky": ("#1c2440", "#2d3a5e"), "floor": "#232b45", "name": "值班室・深夜"},
    "clinic": {"sky": ("#e6f2ef", "#f8fbfa"), "floor": "#c4d6d1", "name": "門診診間"},
    "office": {"sky": ("#e9e4dc", "#f7f4ef"), "floor": "#b8ad9e", "name": "研究室"},
    "lab_rain": {"sky": ("#3b4654", "#56606e"), "floor": "#2f3742", "name": "研究室・雨夜"},
    "gala": {"sky": ("#3b2450", "#6b3f78"), "floor": "#2a1a3a", "name": "週年晚會"},
    "rooftop_night": {"sky": ("#0f1630", "#24305a"), "floor": "#1a1f33", "name": "醫院頂樓"},
    "hall": {"sky": ("#2b3a55", "#41587d"), "floor": "#6b4a3a", "name": "成果發表會"},
}

# ── 角色外觀(立繪用 Canvas 幾何圖形畫) ──
LOOKS = {
    "gu": {"hair": "#1d1d29", "outfit": "#1f2c47", "inner": "#ffffff", "tie": "#7a1f33", "skin": "#f6d8c4"},
    "lin": {"hair": "#6b4a32", "outfit": "#ffffff", "inner": "#4f86c6", "tie": "", "skin": "#f3d2bb",
            "glasses": True},
    "xia": {"hair": "#e0a04a", "outfit": "#3aa6a0", "inner": "#3aa6a0", "tie": "", "skin": "#f8dcc8"},
    "boss": {"hair": "#a7a7a7", "outfit": "#ffffff", "inner": "#8fa3b8", "tie": "#3b5b7a", "skin": "#eccab2"},
    "inv": {"hair": "#2a2a2a", "outfit": "#5a4630", "inner": "#f1e6d2", "tie": "#c9a227", "skin": "#e9c4a8"},
}
LONG_HAIR = {"xia"}            # 這些角色固定長髮;顧言澈/汐依玩家選的性別


class RomanceWindow:
    def __init__(self, root, *, save_path: str) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.root = root
        self.save_path = save_path
        self.data, self._can_save = engine.load_file(save_path)
        self.story: Optional[engine.Story] = None
        self.view: Optional[engine.View] = None
        self._bg_drawn = None
        self._portrait: Optional[tuple] = None     # (角色, 表情) 目前畫在畫面上的
        self._buttons: list = []                   # (x1, y1, x2, y2, callback)
        self._dialogs: list = []                   # 開著的子視窗(老闆鍵一起收)
        self.win = tk.Toplevel(root)
        self.win.title(script.TITLE)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        # 主程式是 DPI 感知:字型(點數)會跟著螢幕縮放,畫布座標(像素)不會 → 整個畫面一起乘 k
        try:
            self.k = max(1.0, float(self.win.tk.call("tk", "scaling")) / (96 / 72))
        except Exception:  # noqa: BLE001
            self.k = 1.0
        self.cv = tk.Canvas(self.win, width=int(W * self.k), height=int(H * self.k), highlightthickness=0, bd=0,
                            bg="#000000")
        self.cv.pack()
        self.cv.bind("<Button-1>", self._click)
        foot = ttk.Frame(self.win, padding=(8, 4))
        foot.pack(fill="x")
        ttk.Label(foot, text="點畫面／空白鍵：下一句　1–4：選項　Esc：立刻收起", foreground="#5b6a68").pack(side="left")
        ttk.Button(foot, text="回標題", command=self.show_title).pack(side="right")
        ttk.Button(foot, text="結局收集", command=self.show_endings).pack(side="right", padx=4)
        ttk.Button(foot, text="狀態", command=self.show_status).pack(side="right")
        ttk.Button(foot, text="對話紀錄", command=self.show_log).pack(side="right", padx=4)
        for key in ("<space>", "<Return>"):
            self.win.bind(key, lambda _e: self.next())
        for n in range(1, 5):
            self.win.bind(str(n), lambda _e, n=n: self._number(n))
        self.win.bind("<Escape>", lambda _e: self.hide())
        self.show_title()

    # ── 視窗 ──
    def exists(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except Exception:  # noqa: BLE001
            return False

    def hide(self) -> None:
        """老闆鍵:立刻收起(進度已經存好)、子視窗一起關掉,從分頁的按鈕再叫出來。"""
        for d in self._dialogs:
            try:
                d.destroy()
            except Exception:  # noqa: BLE001
                pass
        self._dialogs = []
        self._save()
        self.win.withdraw()

    def _dialog(self, title: str):
        """遊戲自己的子視窗:在子視窗上按 Esc 也會整個收起來。"""
        import tkinter as tk
        d = tk.Toplevel(self.win)
        d.title(title)
        d.transient(self.win)
        d.bind("<Escape>", lambda _e: self.hide())
        self._dialogs = [x for x in self._dialogs if x.winfo_exists()] + [d]
        return d

    def present(self) -> None:
        self.win.deiconify()
        self.win.lift()

    def close(self) -> None:
        self._save()
        self.win.destroy()

    def _save(self) -> None:
        if not self._can_save:
            return
        if self.story is not None and self.story.ending is None:
            self.data["save"] = self.story.to_dict()
        engine.save_file(self.save_path, self.data)

    # ── 標題畫面 ──
    def show_title(self) -> None:
        if self.story is not None:
            self._save()
        self.story, self.view = None, None
        self._bg_drawn, self._portrait = None, None
        cv = self.cv
        cv.delete("all")
        self._buttons = []
        self._sky(("#f7d6dc", "#fff4ef"))
        for i in range(14):                                   # 飄落的花瓣
            x, y = 40 + i * 57 % W, 30 + (i * 83) % 300
            cv.create_oval(x, y, x + 10, y + 7, fill="#f4a6b8", outline="")
        cv.create_text(W / 2, 120, text="白袍之下", font=(FONT, 40, "bold"), fill="#8a2f4a")
        cv.create_text(W / 2, 175, text="皮膚科心動處方", font=(FONT, 20), fill="#b0566f")
        cv.create_text(W / 2, 212, text="—— 顧言澈／顧言汐篇 ——", font=(FONT, 11), fill="#a07080")
        saved = engine.Story.from_dict(self.data.get("save"))
        y = 270
        if saved is not None:
            self._button(W / 2, y, f"繼續（第 {saved.ch + 1} 章）", lambda: self._start(saved))
            y += 52
        self._button(W / 2, y, "新遊戲", self.new_game_dialog)
        y += 52
        self._button(W / 2, y, f"結局收集（{len(self.data['endings'])}/{len(script.ENDINGS)}）", self.show_endings)
        cv.create_text(W / 2, H - 24, text="本作人物、醫院、公司皆為虛構。純愛向，不含露骨內容。",
                       font=(FONT, 9), fill="#a08890")
        self._fit("all")

    def new_game_dialog(self) -> None:
        import tkinter as tk
        from tkinter import ttk
        d = self._dialog("新遊戲")
        d.resizable(False, False)
        f = ttk.Frame(d, padding=14)
        f.pack()
        ttk.Label(f, text="你的名字").grid(row=0, column=0, sticky="w")
        name = tk.StringVar(value=(self.story.profile.name if self.story else "小芸"))
        ttk.Entry(f, textvariable=name, width=14).grid(row=0, column=1, columnspan=2, sticky="w", pady=4)
        me = tk.StringVar(value="f")
        li = tk.StringVar(value="m")
        ttk.Label(f, text="我是").grid(row=1, column=0, sticky="w")
        ttk.Radiobutton(f, text="女生", variable=me, value="f").grid(row=1, column=1, sticky="w")
        ttk.Radiobutton(f, text="男生", variable=me, value="m").grid(row=1, column=2, sticky="w")
        ttk.Label(f, text="攻略對象").grid(row=2, column=0, sticky="w")
        ttk.Radiobutton(f, text="顧言澈（男）", variable=li, value="m").grid(row=2, column=1, sticky="w")
        ttk.Radiobutton(f, text="顧言汐（女）", variable=li, value="f").grid(row=2, column=2, sticky="w")
        ttk.Label(f, text="開新遊戲會覆蓋目前的進度（看過的結局會保留）。", foreground="gray").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))

        def go() -> None:
            prof = engine.Profile(name=engine.clean_name(name.get()) or "小芸", me=me.get(), li=li.get())
            d.destroy()
            self.start_new(prof)
        ttk.Button(f, text="開始", command=go).grid(row=4, column=2, sticky="e", pady=(10, 0))
        d.bind("<Return>", lambda _e: go())

    def start_new(self, profile: engine.Profile) -> None:
        self._start(engine.Story(profile))

    def _start(self, story: engine.Story) -> None:
        self.story = story
        self._bg_drawn, self._portrait = None, None
        self.render()

    # ── 操作 ──
    def _fit(self, tag: str) -> None:
        """剛畫好的圖(用 820×520 的座標畫)放大到實際像素。"""
        if self.k != 1.0:
            self.cv.scale(tag, 0, 0, self.k, self.k)

    def _click(self, e) -> None:
        x, y = e.x / self.k, e.y / self.k
        for x1, y1, x2, y2, cb in list(self._buttons):
            if x1 <= x <= x2 and y1 <= y <= y2:
                cb()
                return
        self.next()

    def _number(self, n: int) -> None:
        v = self.view
        if v is None:
            return
        if v.kind == "choice" and n <= len(v.options):
            self.pick(v.options[n - 1][0])
        elif v.kind == "quiz" and n <= len(v.options):
            self.answer(n - 1)

    def next(self) -> None:
        if self.story is None or self.view is None or self.view.kind not in ("say", "title", "quiz_result"):
            return
        self.story.advance()
        self.render()

    def pick(self, index: int) -> None:
        if self.story is not None:
            self.story.choose(index)
            self.render()

    def answer(self, index: int) -> None:
        if self.story is not None:
            self.story.answer(index)
            self.render()

    # ── 畫面 ──
    def render(self) -> None:
        s = self.story
        if s is None:
            return
        v = self.view = s.view()
        cv = self.cv
        cv.delete("ui")
        self._buttons = []
        if v.bg != self._bg_drawn:
            self._draw_scene(v.bg)
            self._portrait = None
        if v.kind == "ending" and v.ending is not None:
            self._ending(v.ending)
            return
        if v.kind == "say" and v.speaker and v.speaker != "me":
            self._draw_portrait(v.speaker, v.expr)
        self._hud()
        if v.kind == "title":
            cv.create_rectangle(0, 180, W, 300, fill="#1a1a24", outline="", tags="ui")
            cv.create_text(W / 2, 240, text=v.text, font=(FONT, 26, "bold"), fill="#ffe7ef", tags="ui")
            cv.create_text(W / 2, 285, text="點一下開始", font=(FONT, 10), fill="#c9b6bd", tags="ui")
        elif v.kind == "say":
            self._textbox(s.speaker_name(v.speaker), v.text)
        elif v.kind == "choice":
            self._textbox("", "")
            self._choices([t for _i, t in v.options], [i for i, _t in v.options], self.pick)
        elif v.kind == "quiz":
            self._textbox("皮膚科小問答", v.text)
            self._choices(v.options, list(range(len(v.options))), self.answer)
        elif v.kind == "quiz_result":
            head = "答對了！醫術 +1、信任 +1" if v.correct else f"答錯了～正確答案是「{v.options[0]}」"
            self._textbox("皮膚科小問答", f"{head}\n{v.text}")
        self._fit("ui")
        self._save()

    def _sky(self, colors: tuple, tag: str = "bg") -> None:
        top, bottom = colors
        r1, g1, b1 = (int(top[i:i + 2], 16) for i in (1, 3, 5))
        r2, g2, b2 = (int(bottom[i:i + 2], 16) for i in (1, 3, 5))
        steps = 24
        for k in range(steps):
            t = k / (steps - 1)
            c = f"#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}"
            self.cv.create_rectangle(0, k * H / steps, W, (k + 1) * H / steps + 1, fill=c, outline="", tags=tag)

    def _draw_scene(self, scene: str) -> None:
        cv = self.cv
        cv.delete("all")
        self._bg_drawn = scene
        sc = SCENES.get(scene, SCENES["meeting"])
        self._sky(sc["sky"])
        cv.create_rectangle(0, 300, W, H, fill=sc["floor"], outline="", tags="bg")
        dark = scene in ("oncall_night", "lab_rain", "gala", "rooftop_night", "hall")
        line = "#55607a" if dark else "#9aa7b4"
        if scene in ("meeting", "clinic", "office", "lab_rain"):            # 窗戶 + 白板/櫃子
            for x in (60, 200):
                cv.create_rectangle(x, 70, x + 110, 210, fill="#cfe6f7" if not dark else "#2a3646",
                                    outline=line, width=3, tags="bg")
                cv.create_line(x + 55, 70, x + 55, 210, fill=line, width=2, tags="bg")
            if scene == "lab_rain":
                for i in range(40):
                    x = 62 + (i * 37) % 250
                    y = 75 + (i * 53) % 130
                    cv.create_line(x, y, x - 4, y + 12, fill="#8fa6c0", tags="bg")
                cv.create_rectangle(380, 220, 470, 290, fill="#1e2a3a", outline="#7fb3ff", width=2, tags="bg")
            else:
                cv.create_rectangle(350, 90, 520, 200, fill="#ffffff", outline=line, width=3, tags="bg")
            cv.create_rectangle(0, 290, W, 300, fill=line, outline="", tags="bg")
        elif scene == "corridor_dusk":
            for x in range(20, W, 130):
                cv.create_rectangle(x, 60, x + 90, 230, fill="#ffd29a", outline="#c98a5a", width=3, tags="bg")
            cv.create_line(0, 300, W, 300, fill="#8a6a55", width=3, tags="bg")
        elif scene == "oncall_night":
            cv.create_rectangle(70, 80, 200, 200, fill="#101830", outline="#4a5a80", width=3, tags="bg")
            cv.create_oval(150, 95, 180, 125, fill="#f4f0c8", outline="", tags="bg")
            cv.create_rectangle(40, 250, 300, 300, fill="#3a4568", outline="", tags="bg")
            cv.create_oval(420, 150, 470, 200, fill="#ffd98a", outline="", tags="bg")
        elif scene == "gala":
            for x in (140, 410, 680):
                cv.create_line(x, 0, x, 50, fill="#d9b86a", width=2, tags="bg")
                for k in range(7):
                    cv.create_oval(x - 30 + k * 9, 50 + (k % 2) * 8, x - 24 + k * 9, 58 + (k % 2) * 8,
                                   fill="#ffe9a8", outline="", tags="bg")
            for i in range(30):
                cv.create_oval((i * 97) % W, 90 + (i * 41) % 180, (i * 97) % W + 4, 94 + (i * 41) % 180,
                               fill="#f7d77c", outline="", tags="bg")
        elif scene == "rooftop_night":
            for i in range(45):
                x, y = (i * 131) % W, (i * 67) % 200
                cv.create_oval(x, y, x + 2, y + 2, fill="#ffffff", outline="", tags="bg")
            for i, x in enumerate(range(0, W, 45)):
                h = 60 + (i * 37) % 90
                cv.create_rectangle(x, 300 - h, x + 38, 300, fill="#1c2340", outline="", tags="bg")
                for wy in range(300 - h + 8, 296, 14):
                    if (x + wy) % 3:
                        cv.create_rectangle(x + 8, wy, x + 14, wy + 6, fill="#ffd98a", outline="", tags="bg")
            cv.create_rectangle(0, 300, W, 312, fill="#3a4060", outline="", tags="bg")
        elif scene == "hall":
            cv.create_rectangle(200, 50, 620, 230, fill="#f4f6fb", outline="#c9b28a", width=4, tags="bg")
            cv.create_text(410, 140, text="研究成果發表會", font=(FONT, 20, "bold"), fill="#41587d", tags="bg")
            for x in range(30, W, 60):
                cv.create_oval(x, 330, x + 34, 360, fill="#2b2b38", outline="", tags="bg")
        cv.create_text(12, 12, anchor="nw", text=sc["name"], font=(FONT, 9), fill="#ffffff" if dark else "#556",
                       tags="bg")
        self._fit("bg")

    def _draw_portrait(self, who: str, expr: str) -> None:
        if who not in LOOKS or self._portrait == (who, expr):
            if who in LOOKS:
                self.cv.tag_raise("char")
            return
        self._portrait = (who, expr)
        cv = self.cv
        cv.delete("char")
        lk = LOOKS[who]
        long_hair = who in LONG_HAIR or (who == "gu" and self.story is not None and self.story.profile.li == "f")
        cx, top = 600, 70
        t = "char"
        hair, skin = lk["hair"], lk["skin"]
        if long_hair:                                          # 長髮(在臉後面)
            cv.create_polygon(cx - 78, top + 40, cx + 78, top + 40, cx + 92, top + 250, cx - 92, top + 250,
                              fill=hair, outline="", tags=t)
        # 身體
        cv.create_polygon(cx - 120, BOX_TOP + 10, cx - 95, top + 215, cx + 95, top + 215, cx + 120, BOX_TOP + 10,
                          fill=lk["outfit"], outline="#2a2a2a", width=2, tags=t)
        cv.create_polygon(cx - 30, top + 212, cx + 30, top + 212, cx, top + 290, fill=lk["inner"], outline="", tags=t)
        if lk["tie"]:
            cv.create_polygon(cx - 9, top + 222, cx + 9, top + 222, cx + 12, top + 285, cx, top + 298,
                              cx - 12, top + 285, fill=lk["tie"], outline="", tags=t)
        cv.create_rectangle(cx - 16, top + 165, cx + 16, top + 215, fill=skin, outline="", tags=t)
        # 臉
        cv.create_oval(cx - 62, top + 30, cx + 62, top + 185, fill=skin, outline="#7a5a4a", width=2, tags=t)
        cv.create_arc(cx - 70, top + 12, cx + 70, top + 120, start=0, extent=180, fill=hair, outline=hair, tags=t)
        cv.create_polygon(cx - 66, top + 66, cx - 40, top + 50, cx + 10, top + 72, cx + 66, top + 60, cx + 66, top + 66,
                          fill=hair, outline="", tags=t)
        if who == "boss":
            cv.create_line(cx - 30, top + 160, cx - 18, top + 166, fill="#b8927a", tags=t)
        if who == "inv":                                       # 梁董的小鬍子
            cv.create_polygon(cx - 20, top + 140, cx, top + 134, cx + 20, top + 140, cx, top + 144,
                              fill=hair, outline="", tags=t)
        ey, ex = top + 108, 28
        dark = "#2b1d1a"
        for sx in (-1, 1):
            x = cx + sx * ex
            if expr in ("smile", "blush"):
                cv.create_arc(x - 11, ey - 6, x + 11, ey + 10, start=20, extent=140, style="arc", outline=dark,
                              width=3, tags=t)
            elif expr == "cold":
                cv.create_line(x - 11, ey + 2, x + 11, ey + 2, fill=dark, width=3, tags=t)
                cv.create_oval(x - 4, ey + 2, x + 4, ey + 8, fill=dark, outline="", tags=t)
            elif expr == "surprised":
                cv.create_oval(x - 8, ey - 9, x + 8, ey + 9, fill="#ffffff", outline=dark, width=2, tags=t)
                cv.create_oval(x - 3, ey - 3, x + 3, ey + 3, fill=dark, outline="", tags=t)
            else:
                cv.create_oval(x - 7, ey - 7, x + 7, ey + 8, fill=dark, outline="", tags=t)
                cv.create_oval(x - 3, ey - 5, x + 1, ey - 1, fill="#ffffff", outline="", tags=t)
            by = ey - 20
            if expr == "sad":                                   # 眉頭往上(八字眉)
                cv.create_line(x - 12, by - 3 * sx, x + 12, by + 3 * sx, fill=hair, width=3, tags=t)
            elif expr in ("cold", "smirk"):                     # 眉頭往下(冷淡/挑眉)
                cv.create_line(x - 12, by + 2 * sx, x + 12, by - 3 * sx, fill=hair, width=3, tags=t)
            else:
                cv.create_line(x - 12, by, x + 12, by, fill=hair, width=3, tags=t)
        if lk.get("glasses"):
            for sx in (-1, 1):
                x = cx + sx * ex
                cv.create_oval(x - 17, ey - 14, x + 17, ey + 14, outline="#5a4a3a", width=2, tags=t)
            cv.create_line(cx - 11, ey, cx + 11, ey, fill="#5a4a3a", width=2, tags=t)
        my = top + 148
        if expr in ("blush",):
            for sx in (-1, 1):
                cv.create_oval(cx + sx * 42 - 13, my - 18, cx + sx * 42 + 13, my - 8, fill="#f7a8b4", outline="",
                               tags=t)
        if expr in ("smile", "blush"):
            cv.create_arc(cx - 14, my - 12, cx + 14, my + 8, start=200, extent=140, style="arc", outline="#8a3a3a",
                          width=3, tags=t)
        elif expr == "smirk":
            cv.create_line(cx - 12, my, cx + 14, my - 5, fill="#8a3a3a", width=3, tags=t)
        elif expr == "sad":
            cv.create_arc(cx - 12, my - 2, cx + 12, my + 14, start=20, extent=140, style="arc", outline="#8a3a3a",
                          width=3, tags=t)
        elif expr == "surprised":
            cv.create_oval(cx - 6, my - 6, cx + 6, my + 6, fill="#8a3a3a", outline="", tags=t)
        else:
            cv.create_line(cx - 10, my, cx + 10, my, fill="#8a3a3a", width=3, tags=t)
        self._fit(t)

    def _hud(self) -> None:
        s = self.story
        if s is None:
            return
        hearts = min(5, s.stats["aff"] // 10)
        text = f"第 {s.ch + 1} 章　{s.speaker_name('gu')} " + "♥" * hearts + "♡" * (5 - hearts)
        self.cv.create_rectangle(W - 290, 6, W - 6, 32, fill="#fff4f6", outline="#d58a9c", tags="ui")
        self.cv.create_text(W - 148, 19, text=text, font=(FONT, 10), fill="#a03a5a", tags="ui")

    def _textbox(self, name: str, text: str) -> None:
        cv = self.cv
        cv.create_rectangle(16, BOX_TOP, W - 16, H - 14, fill="#fffaf6", outline="#b0566f", width=3, tags="ui")
        if name:
            cv.create_rectangle(32, BOX_TOP - 20, 32 + 14 * len(name) + 30, BOX_TOP + 8, fill="#b0566f",
                                outline="", tags="ui")
            cv.create_text(48, BOX_TOP - 6, text=name, anchor="w", font=(FONT, 12, "bold"), fill="#ffffff", tags="ui")
        if text:
            cv.create_text(40, BOX_TOP + 22, text=text, anchor="nw", width=(W - 90) * self.k, font=(FONT, 13),
                           fill="#3a2830", tags="ui")
            if self.view is not None and self.view.kind in ("say", "quiz_result"):
                cv.create_text(W - 40, H - 30, text="▼", font=(FONT, 11), fill="#b0566f", tags="ui")

    def _choices(self, texts: list, ids: list, cb) -> None:
        n = len(texts)
        top = (BOX_TOP - n * 50) / 2 + 10
        for k, (text, i) in enumerate(zip(texts, ids, strict=True)):
            self._button(W / 2, top + k * 50, f"{k + 1}. {text}", lambda i=i: cb(i), width=620)

    def _button(self, x: float, y: float, text: str, cb, width: int = 260) -> None:
        cv = self.cv
        x1, y1, x2, y2 = x - width / 2, y - 19, x + width / 2, y + 19
        cv.create_rectangle(x1, y1, x2, y2, fill="#fff4f6", outline="#b0566f", width=2, tags="ui")
        cv.create_text(x, y, text=text, font=(FONT, 12), fill="#7a2a44", width=(width - 20) * self.k, tags="ui")
        self._buttons.append((x1, y1, x2, y2, cb))

    def _ending(self, e: dict) -> None:
        s = self.story
        if e["id"] not in self.data["endings"]:
            self.data["endings"] = sorted(set(self.data["endings"]) | {e["id"]})
        self.data["save"] = None
        self._save()
        cv = self.cv
        cv.delete("char")
        cv.create_rectangle(70, 60, W - 70, H - 60, fill="#fffaf6", outline="#b0566f", width=4, tags="ui")
        label = f"END　{e['name']}" + (f"（{e['hint']}）" if e["hint"] else "")
        cv.create_text(W / 2, 110, text=label, font=(FONT, 20, "bold"), fill="#8a2f4a", tags="ui")
        body = "\n\n".join(engine.fmt(t, s.profile) for t in e["text"]) if s else ""
        cv.create_text(W / 2, 250, text=body, font=(FONT, 12), fill="#3a2830", width=(W - 220) * self.k,
                       justify="center",
                       tags="ui")
        cv.create_text(W / 2, 360, text=f"已收集結局 {len(self.data['endings'])}/{len(script.ENDINGS)}",
                       font=(FONT, 10), fill="#a07080", tags="ui")
        self._button(W / 2, 410, "回到標題", self.show_title)
        self._fit("ui")
        self.story = None

    # ── 對話框 ──
    def _info(self, title: str, text: str) -> None:
        import tkinter as tk
        from tkinter import ttk
        d = self._dialog(title)
        box = tk.Text(d, width=56, height=20, wrap="char", font=(FONT, 10))
        box.insert("1.0", text)
        box.configure(state="disabled")
        box.pack(padx=10, pady=10)
        ttk.Button(d, text="關閉", command=d.destroy).pack(pady=(0, 10))

    def show_log(self) -> None:
        s = self.story
        self._info("對話紀錄", "\n".join(s.log[-80:]) if s and s.log else "還沒有對話。")

    def show_status(self) -> None:
        s = self.story
        if s is None:
            self._info("狀態", "開始遊戲後才看得到。")
            return
        lines = [f"{script.STAT_NAMES[k]}：{v}" for k, v in s.stats.items()]
        self._info("狀態", f"第 {s.ch + 1} 章\n\n" + "\n".join(lines)
                   + "\n\n好感、信任、醫術、魅力會影響後面的劇情與結局。")

    def show_endings(self) -> None:
        got = set(self.data["endings"])
        lines = []
        for e in script.ENDINGS:
            if e["id"] in got:
                lines.append(f"★ {e['name']}" + (f"（{e['hint']}）" if e["hint"] else ""))
            else:
                lines.append("☆ ？？？" + (f"（{e['hint']}）" if e["hint"] else ""))
        self._info("結局收集", f"已收集 {len(got)}/{len(script.ENDINGS)}\n\n" + "\n".join(lines))
