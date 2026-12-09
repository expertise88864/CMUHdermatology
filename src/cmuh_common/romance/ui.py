# -*- coding: utf-8 -*-
"""戀愛養成遊戲視窗(tkinter)。從主程式「休閒模式」分頁開啟。

畫面全部用 Canvas 畫(場景、角色立繪、對話框),不用任何外部圖片,沒有版權問題。
點畫面 / 空白鍵 / Enter 下一句;選項可以點或按 1–4;Esc 立刻收起視窗(老闆鍵),
再按一次分頁上的按鈕就回來。每一步自動存檔(settings/romance_save.json)。
"""
from __future__ import annotations

from typing import Optional

from . import engine, paint, portrait, scenes, script

FONT = "Microsoft JhengHei UI"
W, H = 820, 520
BOX_TOP = 368

# ── 場景 ──
SCENES = scenes.SCENES                 # 場景表在 scenes.py(測試與劇本檢查用)

# 立繪在 portrait.py(動漫風向量圖;romance/art/ 放了圖檔就用圖檔)。顧言澈/汐依玩家選的性別,其他固定。
FIXED_GENDER = {"lin": "m", "xia": "m", "boss": "m", "inv": "m", "lu": "m",
                "shen": "m", "wen": "m", "qiao": "f", "ning": "f"}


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
        self._new_game: dict = {}                  # 新遊戲視窗的狀態(測試用)
        self._photos: dict = {}                    # 畫在 Canvas 上的 Pillow 圖(要留著參照,不然會被回收)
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
        cv.create_text(W / 2, 212, text="—— 顧言澈／顧言汐篇・陸星野篇 ——", font=(FONT, 11), fill="#a07080")
        saved = engine.Story.from_dict(self.data.get("save"))
        y = 270
        if saved is not None:
            self._button(W / 2, y, f"繼續（第 {saved.ch + 1} 章）", lambda: self._start(saved))
            y += 52
        self._button(W / 2, y, "新遊戲", self.new_game_dialog)
        y += 52
        self._button(W / 2, y, f"結局收集（{len(self.data['endings'])}/{engine.ALL_ENDING_COUNT}）", self.show_endings)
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
        route = tk.StringVar(value="gu")
        me = tk.StringVar(value="f")
        li = tk.StringVar(value="m")
        me_btns = [ttk.Radiobutton(f, text="女生", variable=me, value="f"),
                   ttk.Radiobutton(f, text="男生", variable=me, value="m")]
        li_btns = [ttk.Radiobutton(f, text="顧言澈（男）", variable=li, value="m"),
                   ttk.Radiobutton(f, text="顧言汐（女）", variable=li, value="f")]
        note = ttk.Label(f, text="", foreground="#a03a5a")
        me_label = ttk.Label(f, text="我是")
        li_label = ttk.Label(f, text="攻略對象")

        gu_pick = {"route": "gu", "me": me.get(), "li": li.get()}   # 切回顧言澈篇時還原原本的選擇

        def on_route() -> None:
            bl = route.get() == "lu"
            was_bl = gu_pick["route"] == "lu"
            gu_pick["route"] = route.get()
            if bl == was_bl:                         # 點了已經選著的路線:什麼都不動(外審第 2 輪)
                return
            # 陸星野篇:角色設定固定(兩個人都是男生),畫面上不顯示性別選項、也不標示 BL(使用者 2026-12-09)
            gender_rows = [me_label, li_label] + me_btns + li_btns
            if bl:
                gu_pick.update(me=me.get(), li=li.get())
                me.set("m")
                li.set("m")
                for b in gender_rows:
                    b.grid_remove()
            else:
                me.set(gu_pick["me"])
                li.set(gu_pick["li"])
                for b in gender_rows:
                    b.grid()
            note.configure(text="陸星野篇：角色設定固定，輸入名字就能開始。" if bl else "")
        ttk.Label(f, text="路線").grid(row=1, column=0, sticky="w")
        ttk.Radiobutton(f, text="顧言澈／顧言汐篇", variable=route, value="gu", command=on_route).grid(
            row=1, column=1, sticky="w")
        ttk.Radiobutton(f, text="陸星野篇", variable=route, value="lu", command=on_route).grid(
            row=1, column=2, sticky="w")
        me_label.grid(row=2, column=0, sticky="w")
        li_label.grid(row=3, column=0, sticky="w")
        for k, b in enumerate(me_btns):
            b.grid(row=2, column=1 + k, sticky="w")
        for k, b in enumerate(li_btns):
            b.grid(row=3, column=1 + k, sticky="w")
        note.grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Label(f, text="開新遊戲會覆蓋目前的進度（看過的結局會保留）。", foreground="gray").grid(
            row=5, column=0, columnspan=3, sticky="w", pady=(8, 0))

        def go() -> None:
            prof = engine.Profile(name=engine.clean_name(name.get()) or "小芸", me=me.get(), li=li.get(),
                                  route=route.get())
            d.destroy()
            self.start_new(prof)
        ttk.Button(f, text="開始", command=go).grid(row=6, column=2, sticky="e", pady=(10, 0))
        self._new_game = {"dialog": d, "route": route, "me": me, "li": li, "li_btns": li_btns, "me_btns": me_btns, "on_route": on_route,
                          "go": go}                    # 測試用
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
            self._ending(v.ending, v.after)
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
        """場景背景(scenes.py:漸層、透視地板、窗外城市、光束與雨絲等)。"""
        cv = self.cv
        cv.delete("all")
        self._photos.clear()
        self._bg_drawn = scene
        got = paint.scene_image(scene, self.k)          # 高畫質(Pillow 抗鋸齒、柔光);不行就退回向量圖
        photo = self._to_photo(got[0]) if got is not None else None
        if got is not None and photo is not None:
            self._photos["bg"] = photo
            cv.create_image(0, 0, image=photo, anchor="nw", tags="bg")
            for x, y, kw in got[1]:                     # 場景名稱等文字仍用 Tk 畫,字比較清楚
                cv.create_text(x, y, **{**kw, "tags": "bg"})
        else:
            scenes.draw(cv, scene, "bg")
        self._fit("bg")

    def _to_photo(self, img):
        try:
            from PIL import ImageTk
            return ImageTk.PhotoImage(img, master=self.cv)
        except Exception as e:  # noqa: BLE001 — Pillow 的 Tk 介面不能用就退回向量圖
            paint.last_error = f"ImageTk: {e!r}"
            return None

    def _draw_portrait(self, who: str, expr: str) -> None:
        gender = self.story.profile.li if (who == "gu" and self.story is not None) else FIXED_GENDER.get(who, "m")
        if who not in portrait.STYLES and portrait.art_path(who, gender, expr) is None:
            return                                     # 只有圖檔的角色(沈岸等)沒圖就不畫,不拿別人的臉代替
        if self._portrait == (who, expr):
            self.cv.tag_raise("char")
            return
        self._portrait = (who, expr)
        self.cv.delete("char")
        self._photos.pop("char", None)
        if portrait.art_path(who, gender, expr) is None:  # 沒有圖檔:先試高畫質的程式立繪
            got = paint.portrait_image(who, expr, gender, 612, 30, self.k)
            photo = self._to_photo(got[0]) if got is not None else None
            if got is not None and photo is not None:
                x, y = got[1]
                self._photos["char"] = photo
                self.cv.create_image(x * self.k, y * self.k, image=photo, anchor="nw", tags="char")
                return
        if portrait.draw(self.cv, who, expr, gender, 612, 30, "char", k=self.k) == "vector":
            self._fit("char")

    def _hud(self) -> None:
        s = self.story
        if s is None:
            return
        hearts = min(5, s.stats["aff"] // 10)
        text = f"第 {s.ch + 1} 章　{s.speaker_name('lu' if s.profile.route == 'lu' else 'gu')} " + "♥" * hearts + "♡" * (5 - hearts)
        self.cv.create_rectangle(6, 30, 290, 56, fill="#fff4f6", outline="#d58a9c", tags="ui")   # 左上,不蓋到立繪
        self.cv.create_text(148, 43, text=text, font=(FONT, 10), fill="#a03a5a", tags="ui")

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

    def _ending(self, e: dict, after: bool = False) -> None:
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
        cv.create_text(W / 2, 360, text=f"已收集結局 {len(self.data['endings'])}/{engine.ALL_ENDING_COUNT}",
                       font=(FONT, 10), fill="#a07080", tags="ui")
        if after:                                    # 後日談(使用者 2026-12-08:後續銜接)
            self._button(W / 2 - 140, 410, "看後日談", self.play_epilogue)
            self._button(W / 2 + 140, 410, "回到標題", self.show_title)
        else:
            self._button(W / 2, 410, "回到標題", self.show_title)
        self._fit("ui")

    def play_epilogue(self) -> None:
        if self.story is not None and self.story.start_epilogue():
            self._bg_drawn, self._portrait = None, None
            self.render()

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
        for rid, mod in engine.ROUTES.items():
            lines.append(f"【{engine.ROUTE_NAMES[rid]}】")
            for e in mod.ENDINGS:
                hint = f"（{e['hint']}）" if e["hint"] else ""
                lines.append((f"★ {e['name']}" if e["id"] in got else "☆ ？？？") + hint)
            lines.append("")
        self._info("結局收集", f"已收集 {len(got)}/{engine.ALL_ENDING_COUNT}\n\n" + "\n".join(lines))
