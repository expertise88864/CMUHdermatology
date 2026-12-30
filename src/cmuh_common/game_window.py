# -*- coding: utf-8 -*-
"""休閒小遊戲共用的視窗底座(使用者 2026-12-08:要夠大、能全螢幕、記戰績)。

子類別用 W×H 的基準座標在 self.cv 上畫(render_scene),底座負責:
  - 依畫布實際大小等比例放大並置中(主程式是 DPI 感知,字級用 self.fs(點數) 跟著縮放);
  - 點擊換回基準座標,交給 self.hits 裡的區塊(hit(x1, y1, x2, y2, 回呼));
  - 全螢幕按鈕、F11;Esc 馬上收起、下到一半會存進度(game_saves);一局結束用 record(結果) 記進「我的戰績」(每局只記一次)。
  - 一局結束的勝負卡片(game_fx):record() 之後自動播;標題用 FX_TITLES 或 fx_title(),
    副標取遊戲在狀態列寫的結果文字;「再來一局」呼叫 fx_again()(預設 FX_AGAIN_METHOD)。
"""
from __future__ import annotations

import logging
import re
from typing import Any, Callable, Optional

from .game_saves import Resumable

FONT = "Microsoft JhengHei UI"


def redraw_on_resize(canvas: Any, render: Callable[[], None]) -> None:
    """畫布大小變了才重畫。剛顯示時馬上畫；拉動視窗時等停下來再畫，不然每動一下都要重做整張底圖。"""
    drawn: list[tuple[int, int]] = []
    job: list[str] = []

    def draw() -> None:
        job.clear()
        size = canvas.winfo_width(), canvas.winfo_height()
        if drawn != [size]:
            drawn[:] = [size]
            render()

    def changed(_event: Any) -> None:
        if not drawn and canvas.winfo_ismapped():
            draw()
            return
        if job:
            canvas.after_cancel(job.pop())
        job.append(canvas.after(60, draw))

    def gone(_event: Any) -> None:
        if job:
            canvas.after_cancel(job.pop())

    canvas.bind("<Destroy>", gone)
    for event in ("<Configure>", "<Map>"):             # 顯示前就定好大小的話，只會收到 <Map>
        canvas.bind(event, changed)


def keep_buttons(foot: Any) -> None:
    """視窗最窄也要放得下整列按鈕：主程式的按鈕比較寬，排不下的會整個不見，玩家就沒辦法出牌。"""
    win = foot.winfo_toplevel()
    need = 20 + sum(part.winfo_reqwidth() + 6 for part in foot.winfo_children())       # 也留位置給暫時收起來的按鈕
    least, tall = win.minsize()
    if need > least:
        win.minsize(min(need, win.winfo_screenwidth()), tall)


class ScaledGameWindow(Resumable):
    W, H = 960, 640
    BG = "#1f5f3f"
    FELT: object = False                      # True:鋪絨布牌桌;"wood":鋪木頭桌面(cardart)
    TEXT = 1.0                                # 畫面上文字的大小；牌桌留白多，放大一點比較好讀
    MORE = False                              # True:說明和按鈕排成一行,不常按的收進「更多」(`fill_more`)
    FX = True                                 # 一局結束播勝負演出(拉霸自己決定什麼時候播)
    FX_TITLES: dict = {}                      # 結果 → 大字;沒有就用「勝利！／惜敗／和局」
    FX_AGAIN = "再來一局"
    FX_AGAIN_METHOD = "new_game"

    def __init__(self, root, *, title: str, game_id: str, records_path: str) -> None:
        import tkinter as tk
        from tkinter import ttk

        from . import game_table
        self.root = root
        self.game_id = game_id
        self.records_path = records_path
        self.win = tk.Toplevel(root)
        self.win.title(title)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.minsize(1, 1)                   # 下面依螢幕縮放再設一次
        self.kd = game_table.screen_scale(self.win)
        self.s, self.ox, self.oy = self.kd, 0.0, 0.0
        # 按鈕列先排在最下面,畫布再填滿剩下的空間:視窗縮小時按鈕不會被擠掉。
        # 狀態文字自己一行、按鈕另一行(固定寬度):訊息再長也不會把按鈕擠出視窗
        self.win.minsize(int(560 * self.kd), int(420 * self.kd))
        self.msg, self.foot = game_table.foot_bar(self.win, self.kd, game_table.foot_shade(self.BG, self.FELT), one_line=self.MORE)
        self.cv = tk.Canvas(self.win, width=int(self.W * self.kd), height=int(self.H * self.kd),
                            highlightthickness=0, bd=0, bg=self.BG)
        self.cv.pack(fill="both", expand=True)
        redraw_on_resize(self.cv, self.render)
        self.cv.bind("<Button-1>", self._click)
        ttk.Button(self.foot, text="收起" if self.MORE else "收起 Esc", command=self.hide, width=6 if self.MORE else 8,
                   style=game_table.foot_style(self.foot)).pack(side="right", padx=(0, 4 if self.MORE else 0))
        self.more: Any = game_table.More(self.win, self.foot, self._fill_more) if self.MORE else None
        if not self.MORE:
            ttk.Button(self.foot, text="全螢幕", command=self.toggle_fullscreen, width=7, style=game_table.foot_style(self.foot)).pack(side="right", padx=(0, 4))
        self.win.bind("<F11>", lambda _e: self.toggle_fullscreen())
        self.win.bind("<Escape>", lambda _e: self.hide())        # 有人靠近時馬上收起來；離開全螢幕按 F11
        self.hits: list = []
        self.recorded = False
        self._after = None
        from .game_fx import ResultFx
        self.fx = ResultFx(self.win, self.cv, on_again=self.fx_again, again_text=self.FX_AGAIN)
        self.hover, self.slide = game_table.Hover(self), game_table.Slide(self)
        self.hover.keys()                     # 方向鍵、空白鍵；遊戲自己綁的會蓋過去
        self._fx_token: object = None         # 演出是哪一局的(換局就收掉)

    def button(self, text: str, cmd: Callable[[], None]) -> Any:
        from tkinter import ttk

        from . import game_table
        button = ttk.Button(self.foot, text=text, command=cmd, width=len(text) * 2 + 2 if self.MORE else max(7, len(text) + 1), style=game_table.foot_style(self.foot))
        button.pack(side="right", padx=(0, 6 if self.MORE else 4))
        keep_buttons(self.foot)
        return button

    def _fill_more(self, menu: Any) -> None:
        self.fill_more(menu)
        menu.add_separator()
        menu.add_command(label="離開全螢幕" if self.fullscreen else "全螢幕", accelerator="F11", command=self.toggle_fullscreen)

    def fill_more(self, menu: Any) -> None:
        """「更多」裡這個遊戲自己的項目。"""

    # ── 視窗 ──
    def exists(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except Exception:  # noqa: BLE001
            return False

    def close(self) -> None:
        self.cancel()
        self.fx.dismiss()
        self.win.destroy()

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
            pass

    def later(self, ms: int, fn: Callable[[], None]) -> None:
        self.cancel()

        def run() -> None:
            self._after = None
            fn()
        self._after = self.win.after(ms, run)

    def stop_turn(self) -> None:
        self.cancel()
        self.fx.dismiss()

    def cancel(self) -> None:
        if self._after is not None:
            try:
                self.win.after_cancel(self._after)
            except Exception:  # noqa: BLE001
                pass
            self._after = None

    def say(self, text: str) -> None:
        self.msg.configure(text=text)

    def show_text(self, title: str, text: str) -> None:
        from tkinter import messagebox
        messagebox.showinfo(title, text, parent=self.win)

    def record(self, result: str) -> None:
        """一局結束記一次戰績(win / loss / draw)。"""
        if self.recorded:
            return
        self.recorded = True
        streak = 0
        try:
            from . import game_records
            if game_records.record(self.records_path, self.game_id, result):
                streak = game_records.streak(self.records_path, self.game_id)
        except Exception:  # noqa: BLE001
            logging.warning("[%s] 記戰績失敗", self.game_id, exc_info=True)
        if self.FX:
            from . import game_feats
            self.end_fx(result, streak=streak, badges=game_feats.settle(self, result))

    # ── 勝負演出 ──
    def end_fx(self, result: str, *, streak: int = 0, badges: Optional[list] = None, compact: bool = False) -> None:
        """播這一局的勝負演出(同一局只播一次)。不記戰績的局(用了提示)也可以直接呼叫。"""
        token = getattr(self, "game", None)
        if self.fx.state is not None and token is not None and token is self._fx_token:
            return
        self._fx_token = token
        marks = list(badges or [])
        if result == "win" and streak >= 2:
            marks.insert(0, f"連勝 ×{streak}")
        self.fx.show(result, title=self.fx_title(result), detail_fn=self._fx_detail, badges=marks, compact=compact,
                     look=self.look_back() if result == "loss" else None)

    def look_back(self) -> Optional[tuple[str, Callable[[], None]]]:
        """輸了可以看什麼：(按鈕文字, 動作)。沒有就是「看看盤面」。"""
        return None

    def fx_title(self, result: str) -> str:
        return self.FX_TITLES.get(result, "")

    def fx_again(self) -> None:
        getattr(self, self.FX_AGAIN_METHOD)()

    def _fx_detail(self) -> str:
        """狀態列的結果文字當副標;去掉按鍵說明,「新紀錄」改成徽章。"""
        text = str(self.msg.cget("text"))
        text = re.sub(r"（F2[^）]*）|按「[^」]*」（F2）繼續。|（F2）", "", text).strip()
        if "新紀錄" in text:
            if "新紀錄！" not in self.fx.badges:
                self.fx.badges.append("新紀錄！")
            text = text.replace("新紀錄！", "").strip()
        return text.removeprefix("你贏了！").strip()

    # ── 畫面 ──
    def fs(self, pt: float) -> int:
        return max(6, round(pt * self.TEXT * self.s / self.kd))

    def hit(self, x1: float, y1: float, x2: float, y2: float, cb: Callable[[], None]) -> None:
        self.hits.append((x1, y1, x2, y2, cb))

    def _click(self, e) -> None:
        if self.fx.click(e.x, e.y):                # 勝負演出在畫面上:先給它
            return
        x, y = (e.x - self.ox) / self.s, (e.y - self.oy) / self.s
        for x1, y1, x2, y2, cb in reversed(self.hits):
            if x1 <= x <= x2 and y1 <= y <= y2:
                self.touch()
                cb()
                return

    def click_at(self, x: float, y: float) -> None:
        """測試用:用基準座標點一下。"""
        from types import SimpleNamespace
        self._click(SimpleNamespace(x=self.ox + x * self.s, y=self.oy + y * self.s))

    def render(self) -> None:
        cv = self.cv
        self.slide.stop()
        cv.delete("all")
        self.hits = []
        self.hover.clear()
        cw, ch = cv.winfo_width(), cv.winfo_height()
        if cw < 2 or ch < 2:                        # 還沒排過版才用預設；收著時也照視窗現在的大小，叫回來才不會縮在角落
            cw, ch = int(self.W * self.kd), int(self.H * self.kd)
        self.s = min(cw / self.W, ch / self.H)
        self.ox, self.oy = (cw - self.W * self.s) / 2, (ch - self.H * self.s) / 2
        felt = False
        if self.FELT:
            from . import cardart
            felt = (cardart.draw_wood_table(self, cw, ch) if self.FELT == "wood"
                    else cardart.draw_felt(self, cw, ch, self.BG))
        if not felt:
            cv.create_rectangle(0, 0, self.W, self.H, fill=self.BG, outline="")
        self.render_scene()
        cv.scale("all", 0, 0, self.s, self.s)
        cv.move("all", self.ox, self.oy)
        if getattr(self, "game", None) is not self._fx_token and (self.fx.state is not None or self.fx.pending):
            self.fx.dismiss()                       # 已經換新局(F2、新局按鈕):收掉上一局的演出(含還沒出現的)
        self.fx.redraw()                            # 演出畫在縮放之後(用實際像素),放在最上層
        self.scene_ready()
        self.hover.again()

    def scene_ready(self) -> None:
        """畫好、也放大到定位之後；要讓牌滑進來的遊戲在這裡做。"""

    def render_scene(self) -> None:          # 子類別畫
        raise NotImplementedError
