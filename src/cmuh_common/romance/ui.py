# -*- coding: utf-8 -*-
"""戀愛養成遊戲視窗(tkinter)。從主程式「休閒模式」分頁開啟。

畫面用 Canvas 畫;交付的圖(演出圖、背景、人物照、立繪)第一次打開時由 assets.py 下載,畫面上有進度條;還沒到時用程式畫的簡化畫面。
點畫面 / 空白鍵 / Enter 下一句;選項可以點或按 1–4;Esc 立刻收起視窗(老闆鍵),
再按一次分頁上的按鈕就回來。每一步自動存檔:第二季存在兩個存檔槽(slots.py),
舊版故事與結局收集存在 settings/romance_save.json。
"""
from __future__ import annotations

import os
import time
from typing import Callable, Optional

from . import assets, engine, paint, photos, portrait, scenes, script, slots, uiart

FONT = "Microsoft JhengHei UI"
W, H = 820, 520
BOX_TOP = 368
BAR_X, BAR_Y = 170, 222                 # 下載進度條
TICK_MS = 30                           # 打字機效果每一格的時間

# ── 場景 ──
SCENES = scenes.SCENES                 # 場景表在 scenes.py(測試與劇本檢查用)

# 立繪在 portrait.py(動漫風向量圖;romance/art/ 放了圖檔就用圖檔)。顧言澈/汐依玩家選的性別,其他固定。
FIXED_GENDER = {"lin": "m", "xia": "m", "boss": "m", "inv": "m", "lu": "m",
                "shen": "m", "wen": "m", "qiao": "f", "ning": "f", "bai": "f", "cheng": "m",
                # 第二季(使用者 2026-12-09)
                "zhu": "f", "liao": "f", "tao": "f", "mai": "f", "su": "f", "fang": "f", "he": "f", "gu_m": "m"}
CARD_W, CARD_H, CARD_PAD = 236, 312, 6          # 相片卡片(寫實人物照)的大小與白邊;右側、對話框上方
CARD_CX, CARD_BOTTOM = 640, 358
# 下面那一列要跟畫面一樣寬:左邊的說明短一點,右邊六顆按鈕才放得下
ASK_BYTES = 3 * 1024 * 1024                       # 還缺這麼多圖才先停在下載畫面；只差幾張就直接進遊戲
FOOT_HELP = "空白 下一句　A 自動　Ctrl 快進　右鍵 隱藏　Esc 收起"
RECAP_DAYS = 3                                  # 隔這麼多天再打開，先給兩三句前情（有寫前情的故事才有）


def keep_marks(text: str, width: float, measure: Callable[[str], int]) -> str:
    """句子剛好滿一行時，句號會自己掉到下一行：在前一個字之前先換行，標點就有伴。"""
    rows, row = [], ""
    for ch in text:
        if ch == "\n":
            rows, row = [*rows, row], ""
        elif measure(row + ch) <= width:
            row += ch
        elif ch in "。，、！？；：」』）〉》…" and len(row) > 2:
            cut = len(row) - 1
            while cut > 1 and row[cut] in "。，、！？；：」』）〉》…":
                cut -= 1
            rows, row = [*rows, row[:cut]], row[cut:] + ch
        else:
            rows, row = [*rows, row], ch
    return "\n".join([*rows, row])


def time_left(seen: list, total: int) -> str:
    """照最近的速度估還要多久。seen = [(時間, 已經有的位元組數), …]。"""
    (t0, first), (t1, last) = seen[0], seen[-1]
    if last <= first or t1 - t0 < 2:
        return "正在連線…" if last <= first else "下載中…"
    seconds = (total - last) * (t1 - t0) / (last - first)
    return f"大約還要 {round(seconds / 60)} 分鐘" if seconds >= 90 else f"大約還要 {max(5, round(seconds / 5) * 5)} 秒"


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
        # 介面與手感(使用者 2026-12-09):打字機、自動、快進、隱藏對話框、淡入、按鈕發亮、數值提示
        self._ui_photos: list = []                 # 對話框、按鈕等介面圖(每次重畫換新)
        self._jobs: list = []                      # 打字/閃爍/淡入/自動播放的 after id(重畫時全部取消)
        self._toast_jobs: list = []                # 數值提示自己的動畫(重畫時不取消)
        self._text_font = None                      # 量對話字寬用
        self._typing: Optional[dict] = None        # 正在打字的那一句 {"item", "text", "n"}
        self._indicator = None                     # ▼ 的 Canvas id
        self._auto = False
        self._skip = False
        self._skip_held = False
        self._ui_hidden = False
        self._btn_art: dict = {}                   # 按鈕序號 → (圖 id, 一般圖, 發亮圖)
        self._hover: Optional[int] = None
        self._toasts = 0
        self._art_cache: dict = {}                 # 圖檔立繪 → 已縮放的 PIL 圖
        self._cg_drawn: Optional[str] = None       # 畫面上的演出圖(cg_pack 名稱)
        self._behind_cg: Optional[tuple] = None    # 演出圖蓋住的(角色, 表情)
        self._cg_cache: dict = {}                  # 演出圖 → 已排好版的 PIL 圖(整個畫面大小)
        # 第二季存檔槽(使用者 2026-12-09):None = 舊版故事(進度在 romance_save.json 的 "save")
        self.slot: Optional[int] = None
        self.bookmarks = ""                        # 「繼續上次」的清單檔；開視窗的人給
        self._marked = ""
        self._slot_seq = 0
        self._slot_state = "ok"                    # ok / error(寫不進去)/ conflict(別的視窗存了較新的)
        self._shared_sig: Optional[str] = None     # 共用檔(結局、設定)上次寫入的內容,沒變就不重寫
        self.settings = {"speed": "normal", **self.data.get("settings", {})}
        # 讀過的句子（快進只跳這些）；自己一個檔，換章、收起、關掉時才寫
        self._read_path = os.path.join(os.path.dirname(os.path.abspath(save_path)), "romance_read.json")
        self._read: set = engine.load_read(self._read_path)
        self._read_saved = len(self._read)
        self._recap = ""                           # 正在顯示的前情（"" = 沒有）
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
        foot = ttk.Frame(self.win, padding=(8, 4))
        foot.pack(side="bottom", fill="x")            # 先排下面這一列、先排按鈕:位置不夠時縮的是說明,不是按鈕
        self.cv.pack()
        self.cv.bind("<Button-1>", self._click)
        self.cv.bind("<Button-3>", lambda _e: self.toggle_ui())
        self.cv.bind("<Motion>", self._motion)
        self.cv.bind("<MouseWheel>", lambda e: self.show_log() if e.delta > 0 else self.next())
        ttk.Button(foot, text="回標題", width=0, command=self.show_title).pack(side="right")
        ttk.Button(foot, text="設定", width=0, command=self.show_settings).pack(side="right", padx=4)
        ttk.Button(foot, text="結局收集", width=0, command=self.show_endings).pack(side="right", padx=4)
        ttk.Button(foot, text="狀態", width=0, command=self.show_status).pack(side="right")
        ttk.Button(foot, text="對話紀錄", width=0, command=self.show_log).pack(side="right", padx=4)
        ttk.Button(foot, text="章節", width=0, command=self.show_chapters).pack(side="right")
        self._foot_text = ttk.Label(foot, text=FOOT_HELP, foreground="#5b6a68")
        self._foot_text.pack(side="left")
        for key in ("<space>", "<Return>"):
            self.win.bind(key, lambda _e: self.next())
        for n in range(1, 7):
            self.win.bind(str(n), lambda _e, n=n: self._number(n))
        self.win.bind("<Escape>", lambda _e: self.hide())
        self.win.bind("<FocusOut>", lambda _e: self._hold_skip(False))   # 在別的視窗放開 Ctrl 也要停(外審第 2 輪)
        self.win.bind("<KeyPress-Control_L>", lambda _e: self._hold_skip(True))
        self.win.bind("<KeyRelease-Control_L>", lambda _e: self._hold_skip(False))
        self.win.bind("<KeyPress-Control_R>", lambda _e: self._hold_skip(True))
        self.win.bind("<KeyRelease-Control_R>", lambda _e: self._hold_skip(False))
        for key in ("a", "A"):
            self.win.bind(key, lambda _e: self.toggle_auto())
        for key in ("h", "H"):
            self.win.bind(key, lambda _e: self.toggle_ui())
        self._refreshing = False
        # 現在畫面上每一層缺的圖(背景下載中)。往下點時背景和人物不一定重畫,所以要一層一層記,
        # 那一層換掉或圖到了才清(外審 2026-12-16 第 1 輪)
        self._layer_missing: dict = {"bg": set(), "cg": set(), "char": set()}
        self._asset_job = None
        self._away = False                             # 按 Esc 收起來了:不再催下載
        self._loading: Optional[dict] = None           # 停在下載畫面:{"then" 下載完做什麼, "stuck", "seen" 最近的進度}
        have, total = assets.amount()
        if total - have > ASK_BYTES:
            self.show_download(self.show_title)
        else:
            self.show_title()
        self._watch_assets()

    # ── 圖片背景下載(assets.py)──
    def _watch_assets(self) -> None:
        """視窗開著時才下載;畫面上顯示進度,這個畫面缺的圖到了就換上。全部到齊就停。"""
        if self._asset_job is not None:
            self._cancel(self._asset_job)
            self._asset_job = None
        if self._away or not self.exists():
            return
        have, total = assets.progress()
        job = assets.downloader()
        if have >= total:
            self._foot_text.configure(text=FOOT_HELP)
        else:
            if not job.boosted:
                job.boost("window")
            stuck = job.stuck
            self._foot_text.configure(text="Esc 收起，下載會暫停" if self._loading is not None else
                                      "圖片暫時抓不到，稍後再試，劇情照常。" if stuck else
                                      f"圖片下載中 {self._percent()}%（{have}／{total} 張），先用簡化畫面。")
        if self._loading is not None:
            self._show_progress(have >= total, have < total and job.stuck)
        if not self._ui_hidden and any(assets.has(k) for k in self._waiting):
            self._refresh_pictures()                   # 使用者把對話框藏起來看圖時先不動,叫回來再換
        if (have < total or self._waiting) and self._asset_job is None:      # 換圖時的重畫可能已經排了一個
            self._asset_job = self.win.after(300 if self._loading is not None else 800, self._watch_assets)

    @property
    def _waiting(self) -> set:
        return set().union(*self._layer_missing.values())

    def _unwatch_assets(self) -> None:
        self._away = True
        if self._asset_job is not None:
            self._cancel(self._asset_job)
            self._asset_job = None
        assets.downloader().boost("window", False)
        if self._loading is not None:
            self._loading["seen"] = []                 # 停過就重新估還要多久

    @staticmethod
    def _percent() -> int:
        have, total = assets.amount()
        return min(99, have * 100 // max(1, total)) if have < total else 100

    def show_download(self, then: Callable[[], None], stuck: bool = False) -> None:
        """圖片還沒下載的電腦第一次打開:說明在做什麼、下載到哪裡、還要多久;不想等可以先玩(使用者 2026-12-29)。"""
        seen = self._loading["seen"] if self._loading is not None else []
        self._reset_screen()
        self._loading = {"then": then, "stuck": stuck, "seen": seen}
        cv = self.cv
        have, total = assets.amount()
        cv.create_text(W / 2, 86, text="白袍之下", font=(FONT, 30, "bold"), fill="#8a2f4a")
        cv.create_text(W / 2, 168, text="第一次打開，先下載遊戲圖片" if not have else "還有一些遊戲圖片要下載", font=(FONT, 17, "bold"),
                       fill="#5a3340")
        cv.create_rectangle(BAR_X, BAR_Y, W - BAR_X, BAR_Y + 14, fill="#ffffff", outline="#d9a7b4", tags="ui")
        cv.create_rectangle(BAR_X, BAR_Y, BAR_X, BAR_Y + 14, fill="#b0566f", outline="", tags=("ui", "bar"))
        cv.create_text(BAR_X, BAR_Y + 34, anchor="w", font=(FONT, 12), fill="#5a3340", tags=("ui", "amount"))
        cv.create_text(W - BAR_X, BAR_Y + 34, anchor="e", font=(FONT, 12), fill="#5a3340", tags=("ui", "left"))
        cv.create_text(W / 2, 318, justify="center", font=(FONT, 12), fill="#7a5560", tags="ui",
                       text="圖片暫時抓不到，可能是網路不通。可以再試一次，或先玩。" if stuck else
                       "只要下載一次，之後打開就直接開始。\n關掉視窗會暫停，下次打開會從這裡接著下載。")
        if stuck:
            self._button(W / 2 - 140, 386, "再試一次", self._retry_download)
            self._button(W / 2 + 140, 386, "先玩，用簡化畫面", self._skip_download)
        else:
            self._button(W / 2, 386, "先玩，圖片邊下載邊換上", self._skip_download, width=280)
        self._fit("all")
        self._show_progress(False, stuck)
        self._later(60, self._petals)

    def _show_progress(self, done: bool, stuck: bool) -> None:
        if self._loading is None:
            return
        if done:
            then = self._loading["then"]
            then()
            return
        if stuck != self._loading["stuck"]:
            self.show_download(self._loading["then"], stuck)
            return
        have, total = assets.amount()
        seen = self._loading["seen"]
        seen.append((time.monotonic(), have))
        del seen[:-40]                                 # 約 12 秒內的速度
        cv, k = self.cv, self.k
        cv.coords("bar", BAR_X * k, BAR_Y * k, (BAR_X + (W - 2 * BAR_X) * have / max(1, total)) * k, (BAR_Y + 14) * k)
        cv.itemconfigure("amount", text=f"{have / 1048576:.1f}／{total / 1048576:.1f} MB　{self._percent()}%")
        cv.itemconfigure("left", text="已停止" if stuck else time_left(seen, total))

    def _retry_download(self) -> None:
        assets.downloader().boost("window")
        if self._loading is not None:
            self._loading["seen"] = []
            self.show_download(self._loading["then"])

    def _skip_download(self) -> None:
        if self._loading is not None:
            self._loading["then"]()
            self._watch_assets()

    def _refresh_pictures(self) -> None:
        """缺的圖到了:重畫目前這一句。打到一半的字接著打、自動播放照常、不閃黑幕,旁白時在場的人也留著。"""
        if self.story is None or self.view is None or self.view.kind == "ending":
            self._layer_missing = {k: set() for k in self._layer_missing}
            return
        here, behind = self._portrait, self._behind_cg
        typing = dict(self._typing) if self._typing is not None else None
        self._refreshing = True
        self._bg_drawn = self._cg_drawn = None
        try:
            self.render()
            who = here or behind
            if self._cg_drawn is not None:
                self._behind_cg = self._behind_cg or who
            elif self._portrait is None and who is not None:
                self._draw_portrait(*who)
                self.cv.tag_raise("ui")
            if typing is None:
                self._finish_typing(quiet=True)
                self._after_text()                     # ▼ 與自動播放重新排程
            elif self._typing is not None:
                self._typing.update(acc=typing.get("acc", 0.0), n=typing["n"])
                self.cv.itemconfigure(self._typing["item"], text=self._typing["text"][:typing["n"]])
        finally:
            self._refreshing = False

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
        if self.slot is not None and self.story is not None:
            self._bookmark(self.slot, self.story, final=True)
        self._auto = self._skip = self._skip_held = False
        self._cancel_jobs()
        self._finish_typing(quiet=True)
        self.cv.delete("veil")                         # 淡入途中按 Esc:再打開時不能還蓋著黑幕(外審第 2 輪)
        self._settle_portrait()
        self._settle_cg()
        self._save()
        self._save_read()
        self._unwatch_assets()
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
        self._away = False
        self._watch_assets()

    def let_go(self) -> None:
        """收起來很久了：準備好的圖先放掉，要用時再做；畫面上的不動。"""
        self._art_cache.clear()
        self._cg_cache.clear()
        paint._cache.clear()
        uiart._cache.clear()

    def wake(self) -> None:
        """畫面一直都在，不用重畫。"""

    def close(self) -> None:
        self._unwatch_assets()
        self._cancel_jobs()
        for j in self._toast_jobs:
            self._cancel(j)
        self._save()
        self._save_read()
        self.win.destroy()

    # ── 動畫排程 ──
    def _later(self, ms: int, fn) -> None:
        """排一個動畫步驟;跑完就把自己的 id 移掉(標題畫面的花瓣一直跑也不會累積,外審第 1 輪)。"""
        holder: list = []

        def run() -> None:
            if holder and holder[0] in self._jobs:
                self._jobs.remove(holder[0])
            fn()
        try:
            holder.append(self.win.after(ms, run))
            self._jobs.append(holder[0])
        except Exception:  # noqa: BLE001 — 視窗已經關了
            pass

    def _cancel(self, job) -> None:
        try:
            self.win.after_cancel(job)
        except Exception:  # noqa: BLE001
            pass

    def _cancel_jobs(self) -> None:
        for j in self._jobs:
            self._cancel(j)
        self._jobs = []

    def _save(self) -> None:
        if self.slot is not None:                    # 第二季:進度寫進自己的槽,共用檔只在內容變了才寫
            if self.story is not None and self._slot_state != "conflict":
                state, self._slot_seq = slots.write(slots.slot_path(self.save_path, self.slot), self.story,
                                                    self._slot_seq)
                self._slot_state = state
                if state == "ok":
                    self._bookmark(self.slot, self.story)
            self._save_shared()
            return
        if not self._can_save:
            return
        story = self.story
        if story is not None and story.profile.route != engine.SEASON2:   # 舊版故事的視窗才可以改舊版進度
            if story.ending is None:
                self.data["save"] = story.to_dict()
            if slots.save_shared(self.save_path, self.data, legacy=True):
                self._shared_sig = self._shared_now()
            return
        self._save_shared()                              # 標題畫面:沿用磁碟上的舊版進度(外審第 1 輪)

    def _save_read(self) -> None:
        if len(self._read) != self._read_saved and engine.save_read(self._read_path, self._read):
            self._read_saved = len(self._read)

    def _bookmark(self, slot: int, story: "engine.Story", final: bool = False) -> None:
        """讓休閒頁的「繼續上次」知道看到哪一章；換章、收起時才寫。看完結局就拿掉。"""
        whose = slots.SLOT_NAMES[slot] if slot in slots.LONG_SLOTS else story.profile.name
        note = f"{whose}　{story.chapter_title()}" if story.ending is None else ""
        if self.bookmarks and (final or self._marked != f"{slot}{note}"):
            from ..game_saves import bookmark
            if bookmark(self.bookmarks, f"romance:{slot}", note):
                self._marked = f"{slot}{note}"

    def switch_to(self, slot: str) -> None:
        """從「繼續上次」打開：直接接著看那一份。"""
        number = int(slot.split(":")[1])
        if self._loading is not None:                  # 先讓圖片下載;好了(或按「先玩」)就接著看這一份
            self._loading["then"] = lambda: self.open_slot(number)
        elif self.story is None or self.slot != number:
            self.open_slot(number)

    def _shared_now(self) -> str:
        import json
        return json.dumps([self.data.get("endings"), self.data.get("settings")], sort_keys=True, ensure_ascii=False)

    def _save_shared(self) -> None:
        """結局收集與設定(兩槽和舊版故事共用);舊版故事的進度用磁碟上的,結局與磁碟取聯集。
        寫入成功才記下內容(外審第 1 輪:失敗的不能當作存過,下次要再試)。"""
        if not self._can_save or self._shared_now() == self._shared_sig:
            return
        if slots.save_shared(self.save_path, self.data, legacy=False):
            self._shared_sig = self._shared_now()

    def _refresh_shared(self) -> None:
        """回到標題時重讀共用檔:別的視窗玩過的舊版進度與結局要看得到。"""
        fresh, ok = engine.load_file(self.save_path)
        if ok:
            self.data["save"] = fresh["save"]
            self.data["endings"] = sorted(set(self.data.get("endings") or []) | set(fresh["endings"]))

    def _save_banner(self) -> None:
        """存檔槽寫不進去/被別的視窗搶先:右上角提示,點了重試或重新讀取(進度與畫面都不動)。"""
        if self.slot is None or self._slot_state == "ok":
            return
        if self._slot_state == "conflict":
            text, cb = "另一個視窗存了較新的進度，點這裡重新讀取", lambda: self.open_slot(self.slot or 1)
        else:
            text, cb = "存檔失敗（原本的存檔沒有動），點這裡重試", self._retry_save
        x1, y1, x2, y2 = W - 330, 8, W - 8, 34
        self.cv.create_rectangle(x1, y1, x2, y2, fill="#7a2a44", outline="#ffffff", tags="ui")
        self.cv.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=text, font=(FONT, 9, "bold"), fill="#ffffff",
                            tags="ui")
        self._buttons.append((x1, y1, x2, y2, cb))

    def _retry_save(self) -> None:
        self._slot_state = "ok"
        self.render()

    # ── 標題畫面 ──
    def _reset_screen(self) -> None:
        if self.story is not None:
            self._save()
            self._save_read()
        self.story, self.view = None, None
        self._loading = None
        self._recap = ""
        self._bg_drawn, self._portrait = None, None
        self._cancel_jobs()
        self._typing = None
        self._auto = self._skip = False
        self._ui_hidden = False                          # 隱藏對話框時按「回標題」:標題按鈕要點得到(外審第 1 輪)
        cv = self.cv
        cv.delete("all")
        self._buttons = []
        self._btn_art, self._hover, self._ui_photos = {}, None, []
        self._sky(("#f7d6dc", "#fff4ef"))
        for i in range(18):                                   # 飄落的花瓣(慢慢往下飄)
            x, y = 40 + i * 57 % W, 30 + (i * 83) % 300
            cv.create_oval(x, y, x + 10, y + 7, fill="#f4a6b8" if i % 3 else "#fbd3dc", outline="", tags="petal")

    def show_title(self) -> None:
        """主畫面:上面是長篇(使用者 2026-12-27:少數人寫深),下面是第二季的兩張存檔卡;舊的八條線收在「舊版故事」。"""
        self._reset_screen()
        self.slot = None
        self._refresh_shared()
        cv = self.cv
        cv.create_text(W / 2, 30, text="白袍之下", font=(FONT, 26, "bold"), fill="#8a2f4a")
        self._slot_infos = {}
        gap, count = 13, len(slots.LONG_SLOTS)
        wide = (680 - gap * (count - 1)) / count
        for k, slot in enumerate(slots.LONG_SLOTS):
            self._long_card(slot, 70 + k * (wide + gap), 54, wide)
        cv.create_text(74, 247, text="下班以後，叫我的名字　十五位同事，每位一條短篇", font=(FONT, 11), fill="#a05068", anchor="w")
        for k, slot in enumerate(slots.SLOTS):
            info = slots.read(slots.slot_path(self.save_path, slot))
            self._slot_infos[slot] = info
            self._slot_card(slot, info, 70 + k * 350, 262)
        y = 450
        legacy = engine.Story.from_dict(self.data.get("save")) is not None or bool(self.data["endings"])
        if legacy:
            self._button(W / 2 - 140, y, f"結局收集（{len(self.data['endings'])}/{engine.ALL_ENDING_COUNT}）",
                         self.show_endings)
            self._button(W / 2 + 140, y, "舊版故事（八段心動）", self.show_legacy_title)
        else:
            self._button(W / 2, y, f"結局收集（{len(self.data['endings'])}/{engine.ALL_ENDING_COUNT}）",
                         self.show_endings)
        cv.create_text(W / 2, H - 24, text="本作人物、醫院、公司皆為虛構。", font=(FONT, 9), fill="#a08890")
        self._fit("all")
        self._later(60, self._petals)

    def _slot_card(self, slot: int, info, x: float, y: float) -> None:
        cv = self.cv
        w, h = 330, 156
        if self._ui_image(uiart.textbox(self._px(w), self._px(h)), x, y, tags="all_ui") is None:
            cv.create_rectangle(x, y, x + w, y + h, fill="#fffaf6", outline="#b0566f", width=3)
        cv.create_text(x + w / 2, y + 22, text=slots.SLOT_NAMES[slot], font=(FONT, 13, "bold"), fill="#8a2f4a")
        cx = x + w / 2
        if info.state in ("ok", "restored") and info.story is not None:
            lines = slots.summary(info)
            if info.state == "restored":
                lines[2] = "（存檔壞掉，已從最近一次備份讀回）"
            for k, line in enumerate(lines):
                cv.create_text(cx, y + 48 + k * 23, text=line, font=(FONT, 11 if k < 2 else 9),
                               fill="#3a2830" if k < 2 else "#a07080")
            done = info.story.ending is not None
            self._button(cx, y + 126, "回顧結局" if done else "繼續", lambda s=slot: self.open_slot(s), width=150)
            restart = (x + w - 82, y + h - 43, x + w - 6, y + h - 25)
            cv.create_text(restart[0] + 38, restart[1] + 9, text="重新開始", font=(FONT, 9, "underline"), fill="#b0566f")
            self._buttons.append((*restart, lambda s=slot: self.confirm_restart(s)))
        elif info.state == "busy":
            cv.create_text(cx, y + 72, text="存檔暫時讀不到（可能被其他程式鎖住）。\n稍後再試，進度不會被覆蓋。",
                           font=(FONT, 10), fill="#a03a5a", justify="center")
            self._button(cx, y + 126, "重新整理", self.show_title, width=150)
        else:
            msg = "空的存檔" if info.state == "empty" else "這個存檔讀不懂，原檔已另外保留。"
            cv.create_text(cx, y + 72, text=msg, font=(FONT, 11), fill="#a07080", width=280, justify="center")
            self._button(cx, y + 126, "開始", lambda s=slot: self.new_slot_dialog(s), width=150)

    def _long_card(self, slot: int, x: float, y: float, w: float, h: float = 178) -> None:
        """一篇長篇的卡片:上面照片、篇名、讀到哪裡,下面一句話和「開始／繼續」。"""
        cv, mod = self.cv, engine.ROUTES[slots.LONG_SLOTS[slot]]
        info = self._slot_infos[slot] = slots.read(slots.slot_path(self.save_path, slot))
        if self._ui_image(uiart.textbox(self._px(w), self._px(h)), x, y, tags="all_ui") is None:
            cv.create_rectangle(x, y, x + w, y + h, fill="#fffaf6", outline="#b0566f", width=3)
        # 第一次讀照片要 0.2 秒:視窗先出來,照片一張一張補上
        self._later(30 + 40 * (slot - slots.LONG_SLOT), lambda: self._long_photo(mod, x + 12, y + 12, 78))
        tx, by = x + 82, y + h - 25
        story = info.story if info.state in ("ok", "restored") else None
        cv.create_text(tx, y + 28, text=mod.TITLE, font=(FONT, 16, "bold"), fill="#8a2f4a", anchor="w")
        cv.create_text(tx, y + 53, text=f"{mod.WHO}　十二章", font=(FONT, 10), fill="#a07080", anchor="w")
        if story is not None:
            place = slots.summary(info)[1].split("　")[0] if story.ending is None else "已完結"
            cv.create_text(tx, y + 75, text=place, font=(FONT, 10), fill="#a03a5a", anchor="w")
        note = {"busy": "存檔暫時讀不到，稍後再試，進度不會被覆蓋。", "broken": "這個存檔讀不懂，原檔已另外保留。",
                "restored": "主檔壞了，已從最近一次備份讀回。"}.get(info.state)
        cv.create_text(x + 14, y + 95, text=str(note or mod.BLURB), font=(FONT, 10), fill="#3a2830", anchor="nw", width=(w - 26) * self.k)
        bx = x + w - 62
        if story is not None:
            self._button(bx, by, "回顧" if story.ending else "繼續", lambda: self.open_slot(slot), width=100)
            cv.create_text(x + 40, by, text="重新開始", font=(FONT, 9, "underline"), fill="#b0566f")
            self._buttons.append((x + 8, by - 9, x + 72, by + 9, lambda: self.confirm_restart(slot)))
        elif info.state == "busy":
            self._button(bx, by, "重新整理", self.show_title, width=100)
        else:
            self._button(bx, by, "開始", lambda: self.new_slot_dialog(slot), width=100)

    def _long_photo(self, mod, x: float, y: float, h: float) -> None:
        name = photos.photo_name(mod.LEAD, mod.FIXED_LI, "blush", "")
        card = self._photo_card(name) if name and self.story is None else None
        if card is None:
            return
        scale = h * self.k / card.height
        small = card.resize((round(card.width * scale), round(card.height * scale)))
        self._ui_image((small, 0), x * self.k, y * self.k, tags="all_ui")

    def open_slot(self, slot: int) -> None:
        info = slots.read(slots.slot_path(self.save_path, slot))
        if info.story is None:
            self.show_title()
            return
        self._reset_screen()
        self.slot, self._slot_seq, self._slot_state = slot, info.seq, "ok"
        recaps = getattr(info.story.mod, "RECAPS", ())
        if (info.story.ending is None and info.story.ch < len(recaps) and info.updated
                and time.time() - info.updated > RECAP_DAYS * 86400):
            self._recap = recaps[info.story.ch]
        self._start_story(info.story)

    def confirm_restart(self, slot: int) -> None:
        """重開一槽要再確認一次,並寫明是哪一槽(另一槽不受影響)。"""
        from tkinter import ttk
        info = self._slot_infos.get(slot) if hasattr(self, "_slot_infos") else None
        who = " ".join(x for x in slots.summary(info)[:2]) if info is not None else ""
        d = self._dialog("重新開始")
        d.resizable(False, False)
        f = ttk.Frame(d, padding=14)
        f.pack()
        ttk.Label(f, text=f"確定要清掉「{slots.SLOT_NAMES[slot]}」的進度，重新開始嗎？", font=(FONT, 11, "bold")).pack(anchor="w")
        if who:
            ttk.Label(f, text=f"目前：{who}", foreground="#7a2a44").pack(anchor="w", pady=(6, 0))
        other = "其他故事" if slot in slots.LONG_SLOTS else f"「{slots.SLOT_NAMES[2 if slot == 1 else 1]}」"
        ttk.Label(f, text=f"{other}的存檔和已收集的結局不會受影響。", foreground="gray").pack(anchor="w", pady=(6, 0))
        row = ttk.Frame(f)
        row.pack(fill="x", pady=(12, 0))

        def go() -> None:
            d.destroy()
            self.new_slot_dialog(slot)
        ttk.Button(row, text="取消", command=d.destroy).pack(side="right")
        ttk.Button(row, text=f"清除{slots.SLOT_NAMES[slot]}並重新開始", command=go).pack(side="right", padx=6)
        self._restart = {"dialog": d, "go": go}        # 測試用

    def new_slot_dialog(self, slot: int) -> None:
        """第二季開新遊戲:只填名字、選男生或女生,直接進第一章。"""
        import tkinter as tk
        from tkinter import ttk
        shown = getattr(self, "_slot_infos", {}).get(slot)       # 玩家在卡片上看到的那一版(外審第 1 輪)
        expect = (shown.state, shown.seq) if shown is not None else None
        d = self._dialog(f"{slots.SLOT_NAMES[slot]}・開始")
        d.resizable(False, False)
        f = ttk.Frame(d, padding=14)
        f.pack()
        ttk.Label(f, text="你的名字").grid(row=0, column=0, sticky="w")
        name = tk.StringVar(value="小芸")
        ttk.Entry(f, textvariable=name, width=14).grid(row=0, column=1, columnspan=2, sticky="w", pady=4)
        me = tk.StringVar(value="f")
        ttk.Label(f, text="我是").grid(row=1, column=0, sticky="w")
        ttk.Radiobutton(f, text="女生", variable=me, value="f").grid(row=1, column=1, sticky="w")
        ttk.Radiobutton(f, text="男生", variable=me, value="m").grid(row=1, column=2, sticky="w")
        long = slots.LONG_SLOTS.get(slot)
        ttk.Label(f, text=engine.ROUTES[long].INTRO if long else
                          "你是剛輪調到皮膚科的住院醫師。故事一路往下走，不用選路線；\n"
                          "遇到的每一位同事，不分男女都可能讓你心動。", foreground="gray").grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))

        def go() -> None:
            prof = engine.Profile(name=engine.clean_name(name.get()) or "小芸", me=me.get(), li="f",
                                  route=slots.SLOT_ROUTES[slot])
            d.destroy()
            info = slots.read(slots.slot_path(self.save_path, slot))
            changed = expect is not None and (info.state == "empty") != (expect[0] == "empty") or (
                expect is not None and info.seq != expect[1])
            if info.state == "busy" or changed:        # 讀不到,或別的視窗剛存過:不蓋掉,回去重新看卡片
                self.show_title()
                if changed:
                    self._info("存檔有變動", f"「{slots.SLOT_NAMES[slot]}」剛剛被另一個視窗更新了，請重新確認再開始。")
                return
            self._reset_screen()
            self.slot, self._slot_seq, self._slot_state = slot, info.seq, "ok"
            self._start_story(engine.Story(prof))
        ttk.Button(f, text="開始", command=go).grid(row=3, column=2, sticky="e", pady=(10, 0))
        self._new_slot = {"dialog": d, "name": name, "me": me, "go": go}   # 測試用
        d.bind("<Return>", lambda _e: go())

    def show_legacy_title(self) -> None:
        """舊版故事(2026-12-04～12-09 的八條路線):照舊選線,進度存在 romance_save.json。"""
        self._reset_screen()
        self.slot = None
        self._refresh_shared()
        cv = self.cv
        cv.create_text(W / 2, 120, text="白袍之下", font=(FONT, 40, "bold"), fill="#8a2f4a")
        cv.create_text(W / 2, 175, text="舊版故事・皮膚科心動處方", font=(FONT, 20), fill="#b0566f")
        cv.create_text(W / 2, 212, text=f"—— {len(engine.LEGACY_ROUTES)} 段心動，由你選擇 ——", font=(FONT, 11),
                       fill="#a07080")
        saved = engine.Story.from_dict(self.data.get("save"))
        y = 270
        if saved is not None:
            self._button(W / 2, y, f"繼續（第 {saved.ch + 1} 章）", lambda: self._start(saved))
            y += 52
        self._button(W / 2, y, "新遊戲（選路線）", self.new_game_dialog)
        y += 52
        self._button(W / 2, y, "回到主畫面", self.show_title)
        cv.create_text(W / 2, H - 24, text="本作人物、醫院、公司皆為虛構。",
                       font=(FONT, 9), fill="#a08890")
        self._fit("all")
        self._later(60, self._petals)

    def _petals(self) -> None:
        """標題畫面的花瓣慢慢往下飄,飄出畫面就從上面再出現。"""
        if self.story is not None:
            return
        cv = self.cv
        for i, item in enumerate(cv.find_withtag("petal")):
            cv.move(item, (.35 if i % 2 else -.2) * self.k, (.6 + (i % 4) * .15) * self.k)
            box = cv.coords(item)
            if box and box[1] > H * self.k:
                cv.move(item, 0, -(H * self.k + 20))
        self._later(50, self._petals)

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

        picks = {"route": "gu", "me": me.get(), "li": li.get()}   # 玩家自己選的性別:換路線再換回來要還原

        def on_route() -> None:
            rid = route.get()
            if rid == picks["route"]:                # 點了已經選著的路線:什麼都不動(外審第 2 輪)
                return
            old = engine.ROUTES[picks["route"]]
            if getattr(old, "FIXED_ME", None) is None:
                picks["me"] = me.get()
            if getattr(old, "FIXED_LI", None) is None:
                picks["li"] = li.get()
            picks["route"] = rid
            mod = engine.ROUTES[rid]
            fixed_me, fixed_li = getattr(mod, "FIXED_ME", None), getattr(mod, "FIXED_LI", None)
            # 固定的性別不顯示選項(陸星野篇兩個都固定;新四條只固定對象),也不在畫面上標示 BL(使用者 2026-12-09)
            me.set(fixed_me or picks["me"])
            li.set(fixed_li or picks["li"])
            for widgets, fixed in (([me_label] + me_btns, fixed_me), ([li_label] + li_btns, fixed_li)):
                for b in widgets:
                    b.grid_remove() if fixed else b.grid()
            note.configure(text=getattr(mod, "NOTE", ""))
        ttk.Label(f, text="路線").grid(row=1, column=0, sticky="nw")
        for k, (rid, rname) in enumerate((r, engine.ROUTE_NAMES[r]) for r in engine.LEGACY_ROUTES):   # 兩個一排
            ttk.Radiobutton(f, text=rname, variable=route, value=rid, command=on_route).grid(
                row=1 + k // 2, column=1 + k % 2, sticky="w")
        r0 = 1 + (len(engine.LEGACY_ROUTES) + 1) // 2
        me_label.grid(row=r0, column=0, sticky="w")
        li_label.grid(row=r0 + 1, column=0, sticky="w")
        for k, b in enumerate(me_btns):
            b.grid(row=r0, column=1 + k, sticky="w")
        for k, b in enumerate(li_btns):
            b.grid(row=r0 + 1, column=1 + k, sticky="w")
        note.configure(wraplength=360)
        note.grid(row=r0 + 2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Label(f, text="開新遊戲會覆蓋目前的進度（看過的結局會保留）。", foreground="gray").grid(
            row=r0 + 3, column=0, columnspan=3, sticky="w", pady=(8, 0))

        def go() -> None:
            prof = engine.Profile(name=engine.clean_name(name.get()) or "小芸", me=me.get(), li=li.get(),
                                  route=route.get())
            d.destroy()
            self.start_new(prof)
        ttk.Button(f, text="開始", command=go).grid(row=r0 + 4, column=2, sticky="e", pady=(10, 0))
        self._new_game = {"dialog": d, "route": route, "me": me, "li": li, "li_btns": li_btns, "me_btns": me_btns, "on_route": on_route,
                          "go": go}                    # 測試用
        d.bind("<Return>", lambda _e: go())

    def start_new(self, profile: engine.Profile) -> None:
        self._start(engine.Story(profile))

    def _start(self, story: engine.Story) -> None:
        """舊版故事(選線)開始或繼續。"""
        self.slot = None
        self._start_story(story)

    def _start_story(self, story: engine.Story) -> None:
        self.story, self._loading = story, None
        if story.unmarked:
            story.unmarked = False
            self._read |= engine.past_lines(story)
        self._bg_drawn, self._portrait = None, None
        self.render()

    # ── 操作 ──
    def _fit(self, tag: str) -> None:
        """剛畫好的圖(用 820×520 的座標畫)放大到實際像素。"""
        if self.k != 1.0:
            self.cv.scale(tag, 0, 0, self.k, self.k)

    def _click(self, e) -> None:
        if self._ui_hidden:                          # 隱藏對話框時,點一下只是叫回來
            self.toggle_ui()
            return
        x, y = e.x / self.k, e.y / self.k
        for x1, y1, x2, y2, cb in list(self._buttons):
            if x1 <= x <= x2 and y1 <= y <= y2:
                cb()
                return
        if self._auto and not self._at_break():      # 自動播放中點畫面 = 停下來(不會順便跳一句)
            self.toggle_auto()
            return
        self.next()

    def _hit(self, e) -> Optional[int]:
        x, y = e.x / self.k, e.y / self.k
        for i, (x1, y1, x2, y2, _cb) in enumerate(self._buttons):
            if x1 <= x <= x2 and y1 <= y <= y2:
                return i
        return None

    def _motion(self, e) -> None:
        """滑鼠移到按鈕上:按鈕發亮、游標變成手指。"""
        i = self._hit(e)
        if i == self._hover:
            return
        for j, img_i in ((self._hover, 1), (i, 2)):
            art = self._btn_art.get(j) if j is not None else None
            if art is not None:
                self.cv.itemconfigure(art[0], image=art[img_i])
        self._hover = i
        try:
            self.cv.configure(cursor="hand2" if i is not None else "")
        except Exception:  # noqa: BLE001
            pass

    def _number(self, n: int) -> None:
        v = self.view
        if v is None or self._recap:
            return
        if v.kind == "choice" and n <= len(v.options):
            self.pick(v.options[n - 1][0])
        elif v.kind == "quiz" and n <= len(v.options):
            self.answer(n - 1)

    def next(self) -> None:
        if self._ui_hidden:
            self.toggle_ui()
            return
        if self._recap:                              # 看完前情,接著上次那一句
            self._recap = ""
            self.render()
            return
        if self._typing is not None:                 # 字還在跑:先一次顯示完整句
            self._finish_typing()
            return
        if self.story is None or self.view is None or self.view.kind not in ("say", "title", "quiz_result"):
            return
        node = self.story.node()
        if node is not None:
            self._read.add(engine.line_id(node))
        self.story.advance()
        self.render()

    def pick(self, index: int) -> None:
        if self.story is not None:
            before = dict(self.story.stats)
            self.story.choose(index)
            self.render()
            self._toast({k: v - before.get(k, 0) for k, v in self.story.stats.items()})

    def _at_break(self) -> bool:
        """停在新一章的標題:一次坐下來讀一章剛好,自動播放也在這裡等人點。"""
        s = self.story
        return s is not None and s.ch > 0 and s.epilogue is None and self.view is not None and self.view.kind == "title"

    def _unread(self) -> bool:
        node = self.story.node() if self.story is not None else None
        return (self.settings.get("skip", "read") == "read" and node is not None and node[0] in ("n", "s", "t")
                and engine.line_id(node) not in self._read)

    def _stop_skip(self) -> None:
        """快進到沒讀過的地方就停,說明一下為什麼。"""
        self._skip = False
        self._refresh_quick()
        self._float("這裡開始還沒讀過", "#7d8fb3")

    # ── 自動、快進、隱藏對話框、設定 ──
    def toggle_auto(self) -> None:
        self._auto = not self._auto
        if self._auto:
            self._skip = False
        self._refresh_quick()
        if self._auto and self._typing is None:
            self._after_text()

    def toggle_skip(self) -> None:
        self._skip = not self._skip
        if self._skip:
            self._auto = False
            self._finish_typing()
        self._refresh_quick()
        self._after_text()

    def _hold_skip(self, on: bool) -> None:
        """按住 Ctrl 快進,放開就停(跟一般文字冒險遊戲一樣)。"""
        if on == self._skip_held:
            return
        self._skip_held = on
        self._skip = on
        if on:
            self._auto = False
            self._finish_typing()
            self._after_text()
        self._refresh_quick()

    def toggle_ui(self) -> None:
        """右鍵/H:藏起對話框與介面,只看立繪與場景;再按一次(或點一下)回來。"""
        if self.story is None:
            return
        self._ui_hidden = not self._ui_hidden
        self.cv.itemconfigure("ui", state="hidden" if self._ui_hidden else "normal")
        if not self._ui_hidden and self._indicator is not None and self._typing is not None:
            self.cv.itemconfigure(self._indicator, state="hidden")
        if not self._ui_hidden and self._typing is None:
            self.cv.delete("veil")                     # 淡入/彈跳的收尾會被取消:先直接做完(外審第 3 輪)
            self._settle_portrait()
            self._settle_cg()
            self._cancel_jobs()                        # 叫回來:自動／快進重新排下一步,▼ 重新閃(外審第 2 輪)
            self._after_text()

    def show_settings(self) -> None:
        import tkinter as tk
        from tkinter import ttk
        d = self._dialog("設定")
        d.resizable(False, False)
        f = ttk.Frame(d, padding=14)
        f.pack()
        ttk.Label(f, text="文字速度").grid(row=0, column=0, sticky="w", padx=(0, 10))
        speed = tk.StringVar(value=self.settings.get("speed", "normal"))

        def apply() -> None:
            self.settings["speed"] = speed.get()
            self.data["settings"] = dict(self.settings)
            self._save()
            if self._typing is not None and engine.SPEEDS.get(speed.get(), 45) <= 0:
                self._finish_typing()
        for k, (sid, name) in enumerate(engine.SPEED_NAMES.items()):
            ttk.Radiobutton(f, text=name, variable=speed, value=sid, command=apply).grid(row=0, column=1 + k,
                                                                                          sticky="w")
        skip = tk.StringVar(value=self.settings.get("skip", "read"))

        def apply_skip() -> None:
            self.settings["skip"] = skip.get()
            self.data["settings"] = dict(self.settings)
            self._save()
        ttk.Label(f, text="快進").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=(6, 0))
        for k, (kind, name) in enumerate(engine.SKIPS.items()):
            ttk.Radiobutton(f, text=name, variable=skip, value=kind, command=apply_skip).grid(
                row=1, column=1 + 2 * k, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(f, text="A：自動播放（讀完一句自己往下，換章時停）　按住 Ctrl：快進到下一個選項\n"
                          "右鍵或 H：隱藏對話框看立繪　滑鼠滾輪往上：對話紀錄", foreground="gray").grid(
            row=2, column=0, columnspan=5, sticky="w", pady=(10, 0))
        ttk.Button(f, text="關閉", command=d.destroy).grid(row=3, column=4, sticky="e", pady=(10, 0))
        self._new_settings = {"dialog": d, "speed": speed, "apply": apply, "skip": skip, "apply_skip": apply_skip}   # 測試用

    def answer(self, index: int) -> None:
        if self.story is not None:
            self.story.answer(index)
            self.render()

    # ── 畫面 ──
    def _note_missing(self) -> None:
        """這個畫面有缺圖就開始等。"""
        if self._waiting and self._asset_job is None and not self._away:
            self._asset_job = self.win.after(800, self._watch_assets)

    def render(self) -> None:
        s = self.story
        if s is None:
            return
        self._cancel_jobs()
        self._typing, self._indicator = None, None
        v = self.view = s.view()
        cv = self.cv
        cv.delete("ui")
        cv.delete("veil")
        self._buttons = []
        self._btn_art, self._hover, self._ui_photos = {}, None, []
        self._ui_hidden = False
        new_scene = v.bg != self._bg_drawn
        if new_scene:
            self._draw_scene(v.bg)
            self._portrait = None
            self._behind_cg = None
        had_cg = self._cg_drawn is not None
        assets.asked.clear()
        showing_cg = self._draw_cg(v.cg)                 # 演出圖蓋住背景與立繪;讀不到圖就照常畫立繪
        self._layer_missing["cg"] = set(assets.asked)
        if showing_cg:
            self._layer_missing["char"] = set()           # 演出圖顯示時沒有畫人物
        if v.kind == "ending" and v.ending is not None:
            self._ending(v.ending, v.after)
            return
        if self._recap:
            self._panel("上次讀到", self._recap, "接著讀")
            self._fit("ui")
            return
        if v.kind == "say" and v.speaker and v.speaker != "me":
            if showing_cg:
                self._behind_cg = (v.speaker, v.expr)     # 演出圖後面「在場」的人,收起時要回來
            else:
                self._draw_portrait(v.speaker, v.expr)
        elif had_cg and not showing_cg and self._behind_cg is not None:
            self._draw_portrait(*self._behind_cg)         # 演出圖在旁白句收起:原本在場的人回來(外審第 1 輪)
        if not showing_cg:
            self._behind_cg = None
        self._hud()
        if v.kind == "title":
            cv.create_rectangle(0, 180, W, 300, fill="#1a1a24", stipple="gray75", outline="", tags="ui")
            cv.create_line(W / 2 - 170, 212, W / 2 + 170, 212, fill="#d98aa0", tags="ui")
            cv.create_text(W / 2, 240, text=v.text, font=(FONT, 26, "bold"), fill="#ffe7ef", tags="ui")
            cv.create_line(W / 2 - 170, 268, W / 2 + 170, 268, fill="#d98aa0", tags="ui")
            minutes = getattr(s.mod, "MINUTES", ())
            about = f"大約 {minutes[s.ch]} 分鐘　" if s.epilogue is None and s.ch < len(minutes) else ""
            cv.create_text(W / 2, 285, text=about + "點一下開始", font=(FONT, 10), fill="#c9b6bd", tags="ui")
            if self._at_break():
                self._save_read()
                self._button(W / 2 - 110, 330, "先到這裡", self.hide, width=190)
                self._button(W / 2 + 110, 330, "接著讀", self.next, width=190)
        elif v.kind == "say":
            self._textbox(s.speaker_name(v.speaker), v.text, typing=True)
        elif v.kind == "choice":
            self._textbox("", "")
            self._choices([t for _i, t in v.options], [i for i, _t in v.options], self.pick)
            self._quick_menu()                         # 選項先登記,小選單排在後面(按鈕序號不變)
        elif v.kind == "quiz":
            self._textbox("皮膚科小問答", v.text)
            self._choices(v.options, list(range(len(v.options))), self.answer)
        elif v.kind == "quiz_result":
            head = "答對了！醫術 +1、信任 +1" if v.correct else f"答錯了～正確答案是「{v.options[0]}」"
            self._textbox("皮膚科小問答", f"{head}\n{v.text}", typing=True)
        self._save()
        self._save_banner()                            # 存檔槽寫不進去時的提示(要在縮放前畫)
        self._fit("ui")
        self._note_missing()
        if new_scene and not self._skip and not self._refreshing:
            self._fade_in()
        if self._typing is not None:
            self._later(TICK_MS, self._type_tick)
        else:
            self._after_text()

    # ── 打字機、▼ 閃爍、自動／快進的下一步 ──
    def _type_tick(self) -> None:
        t = self._typing
        if t is None:
            return
        cps = engine.SPEEDS.get(self.settings.get("speed", "normal"), 45)
        if cps <= 0:                                   # 打到一半改成「瞬間」:直接整句顯示(外審第 2 輪)
            self._finish_typing()
            return
        t["acc"] = t.get("acc", 0.0) + cps * TICK_MS / 1000      # 累積小數:慢 0.66、普通 1.35 字/格(外審第 1 輪)
        t["n"] = min(len(t["text"]), max(1, int(t["acc"])))
        self.cv.itemconfigure(t["item"], text=t["text"][:t["n"]])
        if t["n"] >= len(t["text"]):
            self._finish_typing()
        else:
            self._later(TICK_MS, self._type_tick)

    def _finish_typing(self, quiet: bool = False) -> None:
        t, self._typing = self._typing, None
        if t is not None:
            try:
                self.cv.itemconfigure(t["item"], text=t["text"])
            except Exception:  # noqa: BLE001
                pass
        if not quiet:
            self._after_text()

    def _after_text(self) -> None:
        """一句顯示完:▼ 開始閃;自動播放就等一下再往下,快進就馬上往下(停在選項)。"""
        v = self.view
        if v is None or self._typing is not None:
            return
        if self._indicator is not None:
            self.cv.itemconfigure(self._indicator, state="hidden" if self._ui_hidden else "normal")
            self._later(520, self._blink)
        if v.kind not in ("say", "title", "quiz_result"):
            return
        if self._skip:
            if self._unread():
                self._stop_skip()
                return
            self._later(40, self._step_if(lambda: self._skip))
        elif self._auto and not self._at_break():
            self._later(900 + 55 * len(v.text or ""), self._step_if(lambda: self._auto))

    def _step_if(self, still):
        def go() -> None:
            if still() and self._typing is None and not self._ui_hidden:
                self.next()
        return go

    def _blink(self) -> None:
        if self._indicator is None or self._ui_hidden:
            return
        state = self.cv.itemcget(self._indicator, "state")
        self.cv.itemconfigure(self._indicator, state="hidden" if state != "hidden" else "normal")
        self._later(520, self._blink)

    def _fade_in(self) -> None:
        """換場景:從黑色慢慢淡入(半透明遮罩一層一層變淡)。"""
        cw, ch = int(W * self.k), int(H * self.k)
        frames = []
        for a in (230, 170, 110, 55):
            got = uiart.veil(cw, ch, a)
            photo = self._to_photo(got[0]) if got is not None else None
            if photo is None:
                return
            frames.append(photo)
        self._ui_photos += frames
        item = self.cv.create_image(0, 0, image=frames[0], anchor="nw", tags="veil")

        def step(k: int) -> None:
            if k >= len(frames):
                self.cv.delete("veil")
                return
            self.cv.itemconfigure(item, image=frames[k])
            self._later(45, lambda: step(k + 1))
        self._later(45, lambda: step(1))

    def _toast(self, diff: dict) -> None:
        """選完選項:畫面上方浮出「好感 +3」之類的提示,往上飄然後消失。"""
        names = getattr(self.story.mod, "STAT_NAMES", script.STAT_NAMES) if self.story is not None else {}
        parts = [f"{names[k]} {'+' if d > 0 else ''}{d}" for k, d in diff.items() if d and k in names]
        if not parts:
            return
        warm = diff.get("aff", 0) > 0
        self._float(("♥ " if warm else "") + "　".join(parts), "#d9607f" if warm else "#7d8fb3")

    def _float(self, text: str, color: str) -> None:
        """畫面上方浮出一小句,往上飄然後消失。"""
        self.cv.delete("toast")                        # 連續選很快時只留最新一個,不會疊在一起
        self._toasts += 1
        tag = f"toast{self._toasts}"
        w, h = 15 * len(text) + 36, 30
        x, y = W / 2 - w / 2, 64
        got = uiart.pill(round(w * self.k), round(h * self.k), color)
        photo = self._to_photo(got[0]) if got is not None else None
        if got is not None and photo is not None:
            self._ui_photos.append(photo)
            pad = got[1]
            self.cv.create_image(x - pad / self.k, y - pad / self.k, image=photo, anchor="nw", tags=(tag, "toast"))
            keep = photo
        else:
            self.cv.create_rectangle(x, y, x + w, y + h, fill=color, outline="#ffffff", tags=(tag, "toast"))
            keep = None
        self.cv.create_text(W / 2, y + h / 2, text=text, font=(FONT, 11, "bold"), fill="#ffffff", tags=(tag, "toast"))
        self._fit(tag)

        def drift(k: int) -> None:
            if k >= 16 or not self.exists():
                self.cv.delete(tag)
                return
            self.cv.move(tag, 0, -1.2 * self.k)
            self._toast_jobs.append(self.win.after(70, lambda: drift(k + 1)))
            _ = keep                               # 留著圖的參照,動畫結束前不會被回收
        self._toast_jobs = self._toast_jobs[-40:]
        self._toast_jobs.append(self.win.after(500, lambda: drift(0)))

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
        assets.asked.clear()
        got = paint.scene_image(scene, self.k)          # 高畫質(Pillow 抗鋸齒、柔光);不行就退回向量圖
        self._layer_missing = {"bg": set(assets.asked), "cg": set(), "char": set()}
        photo = self._to_photo(got[0]) if got is not None else None
        if got is not None and photo is not None:
            self._photos["bg"] = photo
            cv.create_image(0, 0, image=photo, anchor="nw", tags="bg")
            for x, y, kw in got[1]:                     # 場景名稱等文字仍用 Tk 畫,字比較清楚
                cv.create_text(x, y, **{**kw, "tags": "bg"})
        else:
            scenes.draw(cv, scene, "bg")
        place = getattr(self.story.mod, "PLACES", {}).get(scene) if self.story is not None else None
        if place:                                       # 同一張背景,每個故事可以是不同的地方
            for item in cv.find_withtag("bg"):
                if cv.type(item) == "text" and cv.itemcget(item, "text") == scenes.SCENES[scene]["name"]:
                    x, y = cv.coords(item)               # 每張背景深淺不一:白字加一層深色影子,哪裡都看得清楚
                    for dx, dy in ((1, 1), (-1, 0), (0, -1)):
                        cv.tag_raise(cv.create_text(x + dx, y + dy, text=place, font=cv.itemcget(item, "font"),
                                                    anchor=cv.itemcget(item, "anchor"), fill="#2a1a20", tags="bg"), item)
                    cv.itemconfigure(item, text=place, fill="#ffffff")
                    cv.tag_raise(item, "bg")
        self._fit("bg")

    def _to_photo(self, img):
        try:
            from PIL import ImageTk
            return ImageTk.PhotoImage(img, master=self.cv)
        except Exception as e:  # noqa: BLE001 — Pillow 的 Tk 介面不能用就退回向量圖
            paint.last_error = f"ImageTk: {e!r}"
            return None

    def _gender(self, who: str) -> str:
        return self.story.profile.li if (who == "gu" and self.story is not None) else FIXED_GENDER.get(who, "m")

    def _photo(self, who: str, expr: str) -> Optional[str]:
        """這句要用的寫實人物照(photos.py);沒有就 None(改用插畫立繪)。"""
        faces = getattr(self.story.mod, "FACES", {}) if self.story is not None else {}
        borrowed = photos.borrowed(faces.get((who, expr)), self._bg_drawn or "")
        if borrowed is not None:
            return borrowed
        return photos.photo_name(who, self._gender(who), expr, self._bg_drawn or "")

    def _draw_portrait(self, who: str, expr: str) -> None:
        gender = self._gender(who)
        if who not in portrait.STYLES and not portrait.has_art(who, gender, expr) and self._photo(who, expr) is None:
            return                                     # 只有圖檔的角色(沈岸等)沒圖就不畫,不拿別人的臉代替
        if self._portrait == (who, expr):
            self.cv.tag_raise("char")
            self._settle_portrait()                    # 淡入/彈跳被下一次點擊打斷時,直接回到完整的樣子
            return
        prev = self._portrait
        self._portrait = (who, expr)
        self.cv.delete("char")
        self._photos.pop("char", None)
        self._photos.pop("char_frames", None)
        assets.asked.clear()
        got = self._portrait_pil(who, expr, gender)     # (PIL 圖, 左上角像素座標):圖檔 → Pillow 程式立繪
        self._layer_missing["char"] = set(assets.asked)
        photo = self._to_photo(got[0]) if got is not None else None
        if got is None or photo is None:
            self._char_xy = None                       # 交給 portrait.draw:沒有 Pillow 也能用 Tk 讀 art/ 的 PNG;
            # 只有圖檔的角色讀不了圖時它回 "none",不會畫成別人的臉(外審第 3 輪)
            if portrait.draw(self.cv, who, expr, gender, 612, 30, "char", k=self.k) == "vector":
                self._fit("char")
            return
        img, (x, y) = got
        self._photos["char"] = photo
        self._char_xy = (x, y)
        item = self.cv.create_image(x, y, image=photo, anchor="nw", tags="char")
        if self._skip:
            return
        if prev is None or prev[0] != who:              # 換人:淡入
            frames = [self._to_photo(uiart.faded(img, a)) for a in (.3, .6, .85)]
            if all(frames):
                self._photos["char_frames"] = frames
                self.cv.itemconfigure(item, image=frames[0])

                def step(k: int) -> None:
                    self.cv.itemconfigure(item, image=frames[k] if k < len(frames) else photo)
                    if k < len(frames):
                        self._later(40, lambda: step(k + 1))
                self._later(40, lambda: step(1))
        else:                                           # 同一個人換表情:輕輕彈一下
            hop = 5 * self.k
            self.cv.move(item, 0, -hop)
            self._later(70, lambda: self.cv.move(item, 0, hop))

    def _draw_cg(self, cg: str) -> bool:
        """劇情演出圖(使用者 2026-12-09 交付):整個畫面一張圖,對話框疊在上面;換到新的一張會淡入。
        cg 是 "" 就收起。回傳畫面上是不是正顯示演出圖。"""
        from . import cg_pack
        li = self.story.profile.li if self.story is not None else "m"
        name = cg_pack.resolve(cg, li) if cg else None
        if name is None:
            if self._cg_drawn is not None:
                self.cv.delete("cg")
                self._photos.pop("cg", None)
                self._photos.pop("cg_frames", None)
                self._cg_drawn = None
            return False
        if self._cg_drawn == name and self.cv.find_withtag("cg"):
            self._settle_cg()
            return True
        img = self._cg_image(name)
        photo = self._to_photo(img) if img is not None else None
        if img is None or photo is None:
            if self._cg_drawn is not None:              # 這張還沒下載好:上一張演出圖也要收掉,不能留在畫面上
                self.cv.delete("cg")
                self._photos.pop("cg", None)
                self._photos.pop("cg_frames", None)
                self._cg_drawn = None
            return False
        self.cv.delete("cg")
        if self._portrait is not None:
            self._behind_cg = self._portrait
        self.cv.delete("char")                          # 演出圖顯示時不畫立繪;收起後重新淡入
        self._photos.pop("char", None)
        self._photos.pop("char_frames", None)
        self._portrait = None
        self._cg_drawn = name
        self._photos["cg"] = photo
        item = self.cv.create_image(0, 0, image=photo, anchor="nw", tags="cg")
        if self._skip:
            return True
        rgba = img.convert("RGBA")
        frames = [self._to_photo(uiart.faded(rgba, a)) for a in (.25, .5, .75)]
        if all(frames):
            self._photos["cg_frames"] = frames
            self.cv.itemconfigure(item, image=frames[0])

            def step(k: int) -> None:
                self.cv.itemconfigure(item, image=frames[k] if k < len(frames) else photo)
                if k < len(frames):
                    self._later(50, lambda: step(k + 1))
            self._later(50, lambda: step(1))
        return True

    def _settle_cg(self) -> None:
        photo = self._photos.get("cg")
        if photo is not None:
            for item in self.cv.find_withtag("cg"):
                self.cv.itemconfigure(item, image=photo)

    def _cg_image(self, name: str):
        """排好版的演出圖(實際像素):比例接近畫面就填滿裁邊;接近正方形的圖整張放進來,
        兩側用同一張圖的模糊放大當底,不裁掉人物。"""
        key = (name, round(self.k, 3))
        img = self._cg_cache.get(key)
        if img is not None:
            return img
        from . import cg_pack
        try:                                            # 打包檔壞掉(base64、import)也不能卡住劇情(外審第 1 輪)
            data = cg_pack.load(name)
            if not data:
                return None
            import io

            from PIL import Image, ImageEnhance, ImageFilter
            src = Image.open(io.BytesIO(data)).convert("RGB")
            cw, ch = round(W * self.k), round(H * self.k)
            s = max(cw / src.width, ch / src.height)
            cover = src.resize((max(cw, round(src.width * s)), max(ch, round(src.height * s))), Image.Resampling.LANCZOS)
            left, top = (cover.width - cw) // 2, (cover.height - ch) // 2
            cover = cover.crop((left, top, left + cw, top + ch))
            if (cw * ch) / (round(src.width * s) * round(src.height * s)) >= .85:   # 裁掉不到 15%:直接填滿
                img = cover
            else:
                back = cover.resize((max(1, cw // 10), max(1, ch // 10)), Image.Resampling.BILINEAR)
                back = back.filter(ImageFilter.GaussianBlur(2)).resize((cw, ch), Image.Resampling.BICUBIC)
                img = ImageEnhance.Brightness(back).enhance(.5)
                f = min(cw / src.width, ch / src.height)
                fg = src.resize((max(1, round(src.width * f)), max(1, round(src.height * f))), Image.Resampling.LANCZOS)
                img.paste(fg, ((cw - fg.width) // 2, (ch - fg.height) // 2))
        except Exception as e:  # noqa: BLE001 — 圖壞掉就不顯示演出圖,劇情照走
            paint.last_error = f"cg {name}: {e!r}"
            return None
        if len(self._cg_cache) >= 3:
            self._cg_cache.clear()
        self._cg_cache[key] = img
        return img

    def _settle_portrait(self) -> None:
        photo, xy = self._photos.get("char"), getattr(self, "_char_xy", None)
        if photo is None or xy is None:
            return
        for item in self.cv.find_withtag("char"):
            if self.cv.type(item) == "image":
                self.cv.itemconfigure(item, image=photo)
                self.cv.coords(item, *xy)

    def _portrait_pil(self, who: str, expr: str, gender: str):
        """立繪的 PIL 圖與左上角(實際像素)。寫實人物照做成相片卡片;圖檔照螢幕縮放平滑放大,底部站在對話框上緣。"""
        name = self._photo(who, expr)
        if name is not None:
            card = self._photo_card(name)
            if card is not None:
                return card, ((CARD_CX - CARD_W / 2 - CARD_PAD) * self.k, (CARD_BOTTOM - CARD_H - CARD_PAD * 2) * self.k)
        if portrait.has_art(who, gender, expr):
            key = (who, gender, expr, round(self.k, 3))
            img = self._art_cache.get(key)
            if img is None:
                src = portrait.art_image(who, gender, expr)   # art/ 的 PNG 或打包的立繪
                if src is not None:
                    from PIL import Image
                    img = src.resize((max(1, round(src.width * self.k)), max(1, round(src.height * self.k))),
                                     Image.Resampling.LANCZOS)
                if img is not None:
                    if len(self._art_cache) > 40:
                        self._art_cache.clear()
                    self._art_cache[key] = img
            if img is not None:
                return img, (612 * self.k - img.width / 2, 368 * self.k - img.height)
        if who not in portrait.STYLES:
            return None
        got = paint.portrait_image(who, expr, gender, 612, 30, self.k)
        if got is None:
            return None
        img, (x, y) = got
        return img, (x * self.k, y * self.k)

    def _photo_card(self, name: str):
        """寫實人物照 → 相片卡片(米白邊、淡淡的影子;實際像素)。全身照取上半身,特寫取臉。"""
        key = ("card", name, round(self.k, 3))
        img = self._art_cache.get(key)
        if img is not None:
            return img
        from . import cg_pack
        try:
            data = cg_pack.load(name)
            if not data:
                return None
            import io

            from PIL import Image, ImageDraw, ImageFilter
            src = Image.open(io.BytesIO(data)).convert("RGB")
            close = name.endswith("_close")
            cw = src.width if close else round(src.width * .72)       # 全身照:裁掉兩側,人比較大
            left, top = (src.width - cw) // 2, round(src.height * photos.crop_top(name))
            if name in photos.FACE_BOX:                               # 情境圖借臉用
                x0, y0, size = photos.FACE_BOX[name]
                cw, left, top = round(src.width * size), round(src.width * x0), round(src.height * y0)
            ch = min(src.height, round(cw * CARD_H / CARD_W))
            top = min(src.height - ch, top)
            k = self.k
            pw, ph, pad = round(CARD_W * k), round(CARD_H * k), round(CARD_PAD * k)
            photo = src.crop((left, top, left + cw, top + ch)).resize((pw, ph), Image.Resampling.LANCZOS)
            sh = round(6 * k)
            img = Image.new("RGBA", (pw + pad * 2 + sh, ph + pad * 2 + sh), (0, 0, 0, 0))
            shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(shadow).rectangle((sh, sh, pw + pad * 2 + sh - 1, ph + pad * 2 + sh - 1), fill=(40, 20, 30, 90))
            img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(max(1, sh // 2))))
            ImageDraw.Draw(img).rectangle((0, 0, pw + pad * 2 - 1, ph + pad * 2 - 1), fill=(255, 250, 244, 255),
                                          outline=(222, 196, 204, 255))
            img.paste(photo, (pad, pad))
        except Exception as e:  # noqa: BLE001 — 照片壞掉就退回插畫立繪,劇情照走
            paint.last_error = f"photo {name}: {e!r}"
            return None
        if len(self._art_cache) > 40:
            self._art_cache.clear()
        self._art_cache[key] = img
        return img

    def _ui_image(self, got, x: float, y: float, tags="ui"):
        """把 uiart 畫好的 (圖, pad) 貼在基準座標 (x, y);失敗回 None(呼叫端改畫 Tk 方塊)。"""
        if got is None:
            return None
        photo = self._to_photo(got[0])
        if photo is None:
            return None
        self._ui_photos.append(photo)
        pad = got[1]
        return self.cv.create_image(x - pad / self.k, y - pad / self.k, image=photo, anchor="nw", tags=tags)

    def _px(self, base: float) -> int:
        return max(1, round(base * self.k))

    def _hud(self) -> None:
        s = self.story
        if s is None:
            return
        if "aff" in s.stats:
            hearts = min(5, s.stats["aff"] // 10)
            lead = getattr(s.mod, "LEAD", "gu")
            text = f"第 {s.ch + 1} 章　{s.speaker_name(lead)} " + "♥" * hearts + "♡" * (5 - hearts)
        else:                                            # 第二季不顯示好感分數,只顯示章名
            text = s.chapter_title() if s.epilogue is None else "後日談"
        if self._ui_image(uiart.button(self._px(284), self._px(26)), 6, 30) is None:   # 左上,不蓋到立繪
            self.cv.create_rectangle(6, 30, 290, 56, fill="#fff4f6", outline="#d58a9c", tags="ui")
        self.cv.create_text(148, 43, text=text, font=(FONT, 10), fill="#a03a5a", tags="ui")

    def _textbox(self, name: str, text: str, *, typing: bool = False) -> None:
        cv = self.cv
        x1, y1, x2, y2 = 16, BOX_TOP, W - 16, H - 14
        if self._ui_image(uiart.textbox(self._px(x2 - x1), self._px(y2 - y1)), x1, y1) is None:
            cv.create_rectangle(x1, y1, x2, y2, fill="#fffaf6", outline="#b0566f", width=3, tags="ui")
        if name:
            nw = 14 * len(name) + 34
            if self._ui_image(uiart.nameplate(self._px(nw), self._px(28)), 30, BOX_TOP - 20) is None:
                cv.create_rectangle(30, BOX_TOP - 20, 30 + nw, BOX_TOP + 8, fill="#b0566f", outline="", tags="ui")
            cv.create_text(30 + nw / 2, BOX_TOP - 6, text=name, font=(FONT, 12, "bold"), fill="#ffffff", tags="ui")
        if text:
            from tkinter import font as tkfont
            if self._text_font is None:
                self._text_font = tkfont.Font(cv, font=(FONT, 13))
            text = keep_marks(text, (W - 90) * self.k, self._text_font.measure)
            instant = (not typing or self._skip or engine.SPEEDS.get(self.settings.get("speed", "normal"), 45) <= 0)
            item = cv.create_text(40, BOX_TOP + 24, text=text if instant else "", anchor="nw",
                                  width=(W - 90) * self.k, font=(FONT, 13), fill="#3a2830", tags="ui")
            if not instant:
                self._typing = {"item": item, "text": text, "n": 0}
            if self.view is not None and self.view.kind in ("say", "quiz_result"):
                self._indicator = cv.create_text(W - 40, H - 30, text="▼", font=(FONT, 11), fill="#b0566f",
                                                 state="hidden" if not instant else "normal", tags="ui")
        if self.view is not None and self.view.kind in ("say", "title", "quiz_result"):
            self._quick_menu()

    def _quick_menu(self) -> None:
        """對話框左下角的小選單:自動、快進、紀錄、隱藏。"""
        items = (("自動", self.toggle_auto, self._auto), ("快進", self.toggle_skip, self._skip),
                 ("紀錄", self.show_log, False), ("隱藏", self.toggle_ui, False))
        x = 40
        for label, cb, on in items:
            self.cv.create_text(x, H - 28, text=label, anchor="w", font=(FONT, 9, "bold" if on else "normal"),
                                fill="#b0566f" if on else "#b9a1a9", tags=("ui", "quick", f"quick_{label}"))
            self._buttons.append((x - 4, H - 38, x + 32, H - 18, cb))
            x += 46

    def _refresh_quick(self) -> None:
        for label, on in (("自動", self._auto), ("快進", self._skip)):
            for item in self.cv.find_withtag(f"quick_{label}"):
                self.cv.itemconfigure(item, fill="#b0566f" if on else "#b9a1a9",
                                      font=(FONT, 9, "bold" if on else "normal"))

    def _choices(self, texts: list, ids: list, cb) -> None:
        n = len(texts)
        top = (BOX_TOP - n * 52) / 2 + 10
        for k, (text, i) in enumerate(zip(texts, ids, strict=True)):
            self._button(W / 2, top + k * 52, f"{k + 1}.  {text}", lambda i=i: cb(i), width=640)

    def _button(self, x: float, y: float, text: str, cb, width: int = 260) -> None:
        cv = self.cv
        x1, y1, x2, y2 = x - width / 2, y - 19, x + width / 2, y + 19
        normal = uiart.button(self._px(width), self._px(38))
        hover = uiart.button(self._px(width), self._px(38), hover=True)
        item = self._ui_image(normal, x1, y1)
        hover_photo = self._to_photo(hover[0]) if (item is not None and hover is not None) else None
        if item is not None and hover_photo is not None:
            self._ui_photos.append(hover_photo)
            self._btn_art[len(self._buttons)] = (item, self.cv.itemcget(item, "image"), hover_photo)
        elif item is None:
            cv.create_rectangle(x1, y1, x2, y2, fill="#fff4f6", outline="#b0566f", width=2, tags="ui")
        cv.create_text(x, y, text=text, font=(FONT, 12), fill="#7a2a44", width=(width - 24) * self.k, tags="ui")
        self._buttons.append((x1, y1, x2, y2, cb))

    def _ending(self, e: dict, after: bool = False) -> None:
        s = self.story
        new = e["id"] not in self.data["endings"]
        if new:
            self.data["endings"] = sorted(set(self.data["endings"]) | {e["id"]})
        if self.slot is None:                        # 舊版故事:結局後清掉進度;存檔槽保留結局,卡片上可回顧
            self.data["save"] = None
        self._save()
        if new:                                      # 桌面寵物有開就一起開心
            from .. import fun_events
            fun_events.emit("romance", result="win", counted=True)
        cv = self.cv
        cv.delete("char")
        if self._ui_image(uiart.textbox(self._px(W - 140), self._px(H - 120)), 70, 60) is None:
            cv.create_rectangle(70, 60, W - 70, H - 60, fill="#fffaf6", outline="#b0566f", width=4, tags="ui")
        label = f"END　{e['name']}" + (f"（{e['hint']}）" if e["hint"] else "")
        cv.create_text(W / 2, 110, text=label, font=(FONT, 20, "bold"), fill="#8a2f4a", tags="ui")
        body = "\n\n".join(engine.fmt(t, s.profile) for t in e["text"]) if s else ""
        cv.create_text(W / 2, 250, text=body, font=(FONT, 12), fill="#3a2830", width=(W - 220) * self.k,
                       justify="center",
                       tags="ui")
        cv.create_text(W / 2, 360, text=f"已收集結局 {len(self.data['endings'])}/{engine.ALL_ENDING_COUNT}",
                       font=(FONT, 10), fill="#a07080", tags="ui")
        rows = [("回到標題", self._back_to_title)]
        if after:                                    # 後日談(使用者 2026-12-08:後續銜接)
            rows.insert(0, ("看後日談", self.play_epilogue))
        if s is not None and len(s.marks) > 1:        # 不用從頭:挑一章回去,換個選擇
            rows.insert(len(rows) - 1, ("從某一章重讀", self.show_chapters))
        for i, (text, cb) in enumerate(rows):
            self._button(W / 2 + (i - (len(rows) - 1) / 2) * 200, 410, text, cb, width=184)
        self._fit("ui")

    def _back_to_title(self) -> None:
        if self.slot is None and self.story is not None and self.story.profile.route != engine.SEASON2:
            self.show_legacy_title()
        else:
            self.show_title()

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

    def _panel(self, head: str, body: str, button: str) -> None:
        if self._ui_image(uiart.textbox(self._px(560), self._px(210)), 130, 150) is None:
            self.cv.create_rectangle(130, 150, 690, 360, fill="#fffaf6", outline="#b0566f", width=3, tags="ui")
        self.cv.create_text(W / 2, 182, text=head, font=(FONT, 11), fill="#a07080", tags="ui")
        self.cv.create_text(W / 2, 246, text=body, font=(FONT, 12), fill="#3a2830", width=490 * self.k, tags="ui")
        self._button(W / 2, 326, button, self.next, width=190)

    def show_chapters(self) -> None:
        """讀過的章節:點一下回到那一章的開頭,之前的選擇還在。"""
        from tkinter import ttk
        s = self.story
        if s is None:
            self._info("章節", "開始讀以後才看得到。")
            return
        d = self._dialog("章節")
        d.resizable(False, False)
        f = ttk.Frame(d, padding=14)
        f.pack()
        ttk.Label(f, text="回到讀過的一章，從那裡重讀或換個選擇。\n後面讀過的章還會留在這裡，結局也不會不見。",
                  foreground="gray").pack(anchor="w", pady=(0, 8))
        names = getattr(s.mod, "CHAPTER_NAMES", None)

        def go(ch: int) -> None:
            d.destroy()
            self._auto = self._skip = False
            self._bg_drawn = self._portrait = None
            self._recap = ""
            if s.go_to(ch):
                self.render()
        for ch in sorted(s.marks):
            here = "　（現在在這裡）" if ch == s.ch and s.ending is None else ""
            name = f"第 {ch + 1} 章" + (f"　{names[ch]}" if names else "") + here
            ttk.Button(f, text=name, width=34, command=lambda ch=ch: go(ch)).pack(fill="x", pady=1)
        self._chapters = {"dialog": d, "go": go}         # 測試用

    def show_log(self) -> None:
        s = self.story
        self._info("對話紀錄", "\n".join(s.log[-80:]) if s and s.log else "還沒有對話。")

    def show_status(self) -> None:
        s = self.story
        if s is None:
            self._info("狀態", "開始遊戲後才看得到。")
            return
        memories = getattr(s.mod, "MEMORIES", None)
        if memories is not None:                     # 第二季:不給分數,只列你記住的小事
            got = [t for f, t in memories.items() if f in s.flags]
            self._info("狀態", f"{s.chapter_title()}\n\n你記得的事：\n" + ("\n".join(f"・{t}" for t in got) or "・還沒有")
                       + ("\n\n這些事，後面都會有人提起。" if self.slot in slots.LONG_SLOTS else ""))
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
