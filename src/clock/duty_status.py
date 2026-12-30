"""值班定時打卡的進度視窗：每一張卡是已記錄、等紀錄還是還沒到，出問題時寫出原因。

只看 `DutyClock` 的狀態，不碰打卡網頁；開著或關掉都不影響打卡。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from cmuh_common import ui_theme as theme, ui_widgets
from cmuh_common.ui_layout import Flow, open_window, px

from .duty_clock import MOST_TRIES, DutyClock
from .duty_group import Shown
from .duty_plan import Duty, card_texts, day_text

_EVERY = 1000                               # 幾毫秒看一次有沒有變


def progress(clock: DutyClock, duty: Duty, why: str = "") -> tuple[str, str, bool]:
    """(現在的情況, 補充說明, 要不要注意)。`why` 有內容就是已經結束。"""
    kind, due = duty.next()
    if why:
        if duty.clicked:
            return f"已結束：{why}", f"{duty.clicked:%H:%M} 按的{kind}沒有看到紀錄，請到打卡網頁確認。", True
        if duty.newer_in and duty.last_in:
            return (f"已結束：{why}", f"{duty.last_in:%H:%M} 的上班沒有下班紀錄。現在不要打下班，"
                    "會變成新那一班的下班；請用補登的方式處理。", True)
        if duty.waiting_out and duty.last_in:
            return f"已結束：{why}", f"{duty.last_in:%H:%M} 的上班還沒有下班，請自己到打卡網頁打下班。", True
        return f"已結束：{why}", "", duty.done < duty.count
    if duty.clicked:
        head = f"{duty.clicked:%H:%M} 已按{kind}，等網頁出現紀錄"
        more = "會一直重讀網頁；10 分鐘後確定沒有，" + (
            "才會再按一次。" if duty.tries + 1 < MOST_TRIES else f"就會停止並通知您，因為已經按了 {MOST_TRIES} 次。")
    else:
        press = clock.press_time()
        head = f"下一張：{day_text(due)} {due:%H:%M} {kind}"
        more = f"電腦時間 {press:%H:%M:%S} 打卡。" if press else ""
    if clock.trouble:
        at, what = clock.trouble
        return head, f"{at:%H:%M} {what}，會自動再試。", True
    return head, more, bool(duty.clicked)


class DutyStatus:
    def __init__(self, window: tk.Tk | tk.Toplevel, shown: list[Shown],
                 stop: Callable[[DutyClock], None] = lambda _clock: None, open_log: Callable[[], None] = lambda: None) -> None:
        """`shown` 每個帳號一份；寫了「為什麼結束」的是看上一班的結果。好幾個帳號時上面可以切換。"""
        self.window, self._several, self._stop = window, shown, stop
        self._clock, self._duty, self._why = shown[0]
        self._shown: object = None
        ui_widgets.install(window)
        window.title("值班打卡進度")
        window.configure(background=theme.SURFACE)
        open_window(window, 480, 520, least=(420, 360))
        page = ttk.Frame(window, padding=px(window, 20))
        page.pack(fill="both", expand=True)
        fonts = theme.Fonts(window)
        self.who = tk.IntVar(window, 0)
        if len(shown) > 1:
            names = Flow(page, gap=4)
            names.pack(fill="x", pady=(0, px(window, 12)))
            for n, (_clock, duty, _why) in enumerate(shown):
                names.add(ttk.Radiobutton(names, text=duty.username or f"帳號 {n + 1}", value=n, variable=self.who, style="Choice.TRadiobutton",
                                          command=self._choose))
        self.count = ttk.Label(page, padding=0, foreground=theme.MUTED)
        self.count.pack(anchor="w")
        self.head = ttk.Label(page, padding=0, font=fonts.get(18, bold=True), wraplength=px(window, 430), justify="left")
        self.head.pack(anchor="w", pady=(px(window, 2), 0))
        self.more = ttk.Label(page, padding=0, wraplength=px(window, 430), justify="left")
        self.more.pack(anchor="w", pady=(px(window, 4), px(window, 12)))
        buttons = ttk.Frame(page)
        buttons.pack(side="bottom", fill="x", pady=(px(window, 14), 0))
        self.stop = ttk.Button(buttons, text="停止定時打卡", command=self._ask_to_stop)
        self.stop.pack(side="left")
        ttk.Button(buttons, text="開啟執行紀錄", command=open_log).pack(side="left", padx=px(window, 8))
        ttk.Button(buttons, text="關閉視窗", command=window.destroy).pack(side="right")
        table = ttk.Frame(page)
        table.pack(fill="both", expand=True)
        self.table = ttk.Treeview(table, columns=("n", "in", "out"), show="headings", height=6, selectmode="none")
        for column, title, width in (("n", "組", 64), ("in", "上班", 180), ("out", "下班", 180)):
            self.table.heading(column, text=title, anchor="w")
            self.table.column(column, width=px(window, width), anchor="w", stretch=column != "n")
        self.table.tag_configure("part", background=theme.HOVER)
        self.table.tag_configure("now", background=theme.KEY)
        self.table.tag_configure("later", foreground=theme.FADED)
        bar = ttk.Scrollbar(table, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(side="left", fill="both", expand=True)
        self.show()
        window.after(_EVERY, self._again)

    def _choose(self) -> None:
        self._clock, self._duty, self._why = self._several[self.who.get()]
        self._shown = None
        self.show()

    def _again(self) -> None:
        if not self.table.winfo_exists():
            return
        self.show()
        self.window.after(_EVERY, self._again)

    def show(self) -> None:
        """只有內容變了才重畫。"""
        if not self._why and self._clock.duty is not self._duty and self._clock.last:       # 剛剛結束
            self._why = self._clock.last[1]
            self._several[self.who.get()] = self._clock, self._duty, self._why
        duty, ended = self._duty, bool(self._why)
        head, more, careful = progress(self._clock, duty, self._why)
        cards = card_texts(duty, ended)
        if (now := (duty.done, head, more, careful, cards)) == self._shown:
            return
        first = self._shown is None
        self._shown = now
        self.count.configure(text=f"{day_text(duty.start)}　完成 {duty.done}／{duty.count} 組" + (f"，分 {len(duty.parts)} 段" if duty.parts else ""))
        self.head.configure(text=head, foreground=theme.INK)
        self.more.configure(text=more, foreground=theme.STOPPED.ink if careful else theme.MUTED)
        self.stop.state(["disabled" if ended else "!disabled"])
        top = self.table.yview()[0]
        self.table.delete(*self.table.get_children())
        for n, card in enumerate(cards, 1):
            tag = "now" if n == duty.done + 1 and not ended else "later" if n > duty.done + (duty.waiting_out or not ended) else ""
            number, nth = duty.place(n - 1)
            if nth == 1 and duty.parts:
                self.table.insert("", "end", iid=f"part{number}", values=(f"第 {number} 段", "", ""), tags=("part",))
            self.table.insert("", "end", iid=str(n), values=(nth, *card), tags=(tag,))
        if first:
            self.table.see(str(min(duty.done + 1, duty.count)))
        else:
            self.table.yview_moveto(top)

    def _ask_to_stop(self) -> None:
        self._stop(self._clock)
        self.show()
