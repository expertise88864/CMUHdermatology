"""主程式的「休閒模式」頁：小蟎現況、繼續上次、今日挑戰、全部的遊戲（使用者 2026-12-24 定案的排法）。

主程式只呼叫 `build_leisure_tab`。遊戲怎麼開在 `game_launcher`，小圖在 `game_pictures`，小蟎的卡片在 `desk_pet/card.py`。
"""
from __future__ import annotations

import logging
import time
import tkinter as tk
from collections.abc import Callable
from datetime import date, datetime
from tkinter import ttk
from typing import Any

from . import game_records, game_saves, picture_store
from . import ui_theme as theme
from .desk_pet.card import PetCard
from .game_launcher import DAILY, GAMES, Launcher
from .ui_layout import PAGE_WIDTH, Columns, ScrollArea

GROUPS = (("牌類", ("bigtwo", "pickred", "sevens", "mahjong", "bridge")),
          ("棋類與益智", ("minesweeper", "gomoku", "xiangqi", "checkers", "sudoku", "nonogram")),
          ("故事與運氣", ("dinner", "romance", "dicepoker")))
MORE = ("deduction", "colorcard", "slots")                      # 平常收在最下面的「更多遊戲」（使用者 2026-12-27）
_LOOK_EVERY_MS = 3000
_RESUME_MOST = 3


def build_leisure_tab(parent: Any, *, pet: Any = None, pet_var: Any = None,
                      on_pet_toggle: Callable[[], None] = lambda: None, scale: float = 1.0) -> LeisurePage:
    page = LeisurePage(parent, pet, pet_var, on_pet_toggle, scale)
    page.pack(fill="both", expand=True)
    return page


def ago(at: float, now: datetime) -> str:
    """「12 分鐘前」「昨天」「12/20」。"""
    then = datetime.fromtimestamp(at)
    minutes = int((now - then).total_seconds() // 60)
    if minutes < 1:
        return "剛剛"
    if minutes < 60:
        return f"{minutes} 分鐘前"
    days = (now.date() - then.date()).days
    if days == 0:
        return f"{minutes // 60} 小時前"
    return "昨天" if days == 1 else f"{then.month}/{then.day}"


class LeisurePage(ScrollArea):
    def __init__(self, parent: tk.Misc, pet: Any, shown: Any, on_toggle: Callable[[], None], scale: float) -> None:
        super().__init__(parent, PAGE_WIDTH, centered=True)
        self._fonts = fonts = theme.Fonts(self, scale)
        self._games = Launcher(parent, self._changed)
        self._timer = ""
        self._seen: Any = None
        body = self.body
        PetCard(body, fonts, pet, shown, on_toggle).pack(fill="x")

        pair = Columns(body, least=420, gap=16)
        pair.pack(fill="x", pady=(fonts.px(16), 0))
        self._resume = self._list_card(pair.add(), "繼續上次")
        self._daily = self._list_card(pair.add(), "今日挑戰")

        head = ttk.Frame(body)
        head.pack(fill="x", pady=(fonts.px(22), 0))
        ttk.Label(head, text="全部遊戲", font=fonts.get(17, bold=True), padding=0).pack(side="left")
        ttk.Label(head, text="玩到一半按 Esc 收起來，下次接著玩。", font=fonts.get(13), foreground=theme.MUTED, padding=0).pack(
            side="left", padx=(fonts.px(12), 0), pady=(fonts.px(3), 0))
        ttk.Button(head, text="戰績與成就", command=self._show_records).pack(side="right")
        self._tiles: dict[str, GameTile] = {}
        for title, group in GROUPS:
            ttk.Label(body, text=title, font=fonts.get(13), foreground=theme.MUTED, padding=0).pack(
                anchor="w", pady=(fonts.px(14), fonts.px(6)))
            self._grid(body, group).pack(fill="x")
        more = ttk.Frame(body)
        more.pack(fill="x", pady=(fonts.px(16), 0))
        self._more = ttk.Button(more, command=self._toggle_more)
        self._more.pack(anchor="w")
        self._more_grid = self._grid(more, MORE)
        self._toggle_more(False)
        _pictures_row(body)
        self.follow_wheel()
        self._waiting = list(self._tiles)
        self.after(30, self._next_picture)              # 還沒打開這一頁也先畫，打開時就都有了
        self.bind("<Map>", lambda _e: self._look())
        self.bind("<Destroy>", lambda e: self._stop() if e.widget is self else None)

    def _grid(self, parent: ttk.Frame, group: tuple[str, ...]) -> _TileGrid:
        fonts = self._fonts
        grid = _TileGrid(parent, fonts.px(172), fonts.px(12))
        for game_id in group:
            self._tiles[game_id] = tile = GameTile(grid, fonts, GAMES[game_id].name, lambda g=game_id: self._games.open(g))
            grid.add(tile)
        return grid

    def _toggle_more(self, show: bool | None = None) -> None:
        show = not self._more_grid.winfo_manager() if show is None else show
        self._more.configure(text="收起" if show else f"更多遊戲（{len(MORE)}）")
        if show:
            self._more_grid.pack(fill="x", pady=(self._fonts.px(10), 0))
        else:
            self._more_grid.pack_forget()
        self.follow_wheel()

    def _list_card(self, column: ttk.Frame, title: str) -> ttk.Frame:
        fonts = self._fonts
        box = ttk.Frame(column, style="Card.TFrame", padding=(fonts.px(18), fonts.px(14)))
        box.pack(fill="both", expand=True)
        ttk.Label(box, text=title, font=fonts.get(17, bold=True), padding=0).pack(anchor="w", pady=(0, fonts.px(6)))
        rows = ttk.Frame(box)
        rows.pack(fill="both", expand=True)
        return rows

    # ── 更新 ──
    def _next_picture(self) -> None:
        """小圖分批放，一次最多忙 15 毫秒左右，畫面不會卡住。"""
        end = time.monotonic() + 0.015
        while self._waiting and self.winfo_exists():
            game_id = self._waiting.pop(0)
            try:
                self._tiles[game_id].picture(picture_store.picture(game_id, self._fonts.factor * 0.94, _drawn))
            except Exception:  # noqa: BLE001 — 少一張圖還是可以玩
                logging.warning("[休閒模式] %s 的小圖畫不出來", game_id, exc_info=True)
            if time.monotonic() > end:
                self.after(5, self._next_picture)
                return

    def _changed(self) -> None:
        if self.winfo_exists():
            self._look()

    def _look(self) -> None:
        """看得到這一頁時每隔一下更新；換到別頁就停。"""
        self._stop()
        self._show()
        if self.winfo_viewable():
            self._timer = self.after(_LOOK_EVERY_MS, self._look)

    def _stop(self) -> None:
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = ""

    def _show(self) -> None:
        from .paths import get_conf_path
        now = datetime.now()
        today = date.today().isoformat()
        saves = [(slot, row) for slot, row in game_saves.saved(get_conf_path(game_saves.FILE))
                 if slot.split(":")[0] in GAMES and row["state"].get("day") in (None, "", today)]
        resume = [(slot, GAMES[slot.split(":")[0]].name, str(row["note"]), ago(row["at"], now)) for slot, row in saves[:_RESUME_MOST]]
        halfway = {slot for slot, _row in saves}
        daily = [(game_id, name, game_records.daily_seconds(get_conf_path, game_id, today), slot in halfway)
                 for game_id, (name, slot) in DAILY.items()]
        records = game_records.short(get_conf_path)
        seen = resume, daily, records, halfway
        if seen == self._seen:
            return
        self._seen = seen
        self._fill_resume(resume)
        self._fill_daily(daily)
        playing = {slot.split(":")[0] for slot in halfway}
        for game_id, tile in self._tiles.items():
            tile.note(("看到一半" if game_id == "romance" else "下到一半") if game_id in playing else records.get(game_id) or GAMES[game_id].note, game_id in playing)
        self.follow_wheel()

    def _fill_resume(self, rows: list[tuple[str, str, str, str]]) -> None:
        _clear(self._resume)
        if not rows:
            self._line(self._resume, 0, "", "沒有下到一半的遊戲。今天可以試試：")
            others = [game_id for game_id in GAMES if game_id not in DAILY and game_id not in MORE]
            first = date.today().toordinal() * 2 % len(others)
            for n, game_id in enumerate((others[first], others[(first + 1) % len(others)]), 1):
                line = self._line(self._resume, n, GAMES[game_id].name, GAMES[game_id].note)
                ttk.Button(line, text="開始", command=lambda g=game_id: self._games.open(g)).pack(side="right")
        for n, (slot, name, note, when) in enumerate(rows):
            line = self._line(self._resume, n, name, f"{note}　{when}")
            ttk.Button(line, text="繼續", style="Primary.TButton" if n == 0 else "TButton",
                       command=lambda s=slot: self._games.open(s.split(":")[0], slot=s)).pack(side="right")

    def _fill_daily(self, rows: list[tuple[str, str, float, bool]]) -> None:
        _clear(self._daily)
        for n, (game_id, name, seconds, halfway) in enumerate(rows):
            line = self._line(self._daily, n, GAMES[game_id].name, name)
            if seconds:
                ttk.Label(line, text=f"完成　{int(seconds) // 60}:{int(seconds) % 60:02d}" if seconds > 0 else "破案了", font=self._fonts.get(14),
                          foreground=theme.GOOD, padding=(0, self._fonts.px(6))).pack(side="right")
            else:
                ttk.Button(line, text="繼續" if halfway else "開始", command=lambda g=game_id: self._games.open(g, daily=True)).pack(side="right")

    def _line(self, parent: ttk.Frame, n: int, name: str, note: str) -> ttk.Frame:
        fonts = self._fonts
        if n:
            tk.Frame(parent, background=theme.HAIRLINE, height=1).pack(fill="x")
        line = ttk.Frame(parent)
        line.pack(fill="x", pady=fonts.px(6))
        if name:
            ttk.Label(line, text=name, font=fonts.get(15, bold=True), padding=0).pack(side="left", padx=(0, fonts.px(12)))
        ttk.Label(line, text=note, font=fonts.get(13), foreground=theme.MUTED, padding=0).pack(side="left")
        return line

    def _show_records(self) -> None:
        try:
            from . import game_trophies
            from .paths import get_conf_path
            game_trophies.TrophyWindow(self, get_conf_path)
        except Exception:  # noqa: BLE001
            logging.warning("[戰績] 開啟失敗（不影響其他功能）", exc_info=True)


def _drawn(game_id: str, scale: float) -> Any:
    from .game_pictures import picture
    return picture(game_id, scale)


def _clear(frame: ttk.Frame) -> None:
    for child in frame.winfo_children():
        child.destroy()


class GameTile(ttk.Frame):
    """一個遊戲：小圖、名稱、一行戰績；整塊可以點，也可以用 Tab 和 Enter。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, title: str, command: Callable[[], None]) -> None:
        super().__init__(parent, style="Tool.TFrame", padding=fonts.px(6), cursor="hand2", takefocus=True)
        self.title, self._command, self._down = title, command, False
        self._blank = tk.PhotoImage(master=self)
        self._picture = tk.Label(self, bd=0, height=fonts.px(98), width=1, background=theme.HAIRLINE, image=self._blank)
        self._picture.pack(fill="x")
        ttk.Label(self, text=title, font=fonts.get(15, bold=True), padding=0).pack(anchor="w", padx=fonts.px(8), pady=(fonts.px(8), 0))
        self._note = ttk.Label(self, font=fonts.get(12.5), foreground=theme.MUTED, padding=0)
        self._note.pack(anchor="w", padx=fonts.px(8), pady=(fonts.px(1), fonts.px(6)))
        for event, on in (("<Enter>", True), ("<Leave>", False), ("<FocusIn>", True), ("<FocusOut>", False)):
            self.bind(event, lambda _e, on=on: self.state(["active" if on else "!active"]))
        for part in (self, *self.winfo_children()):
            part.bind("<Button-1>", self._pressed)
            part.bind("<ButtonRelease-1>", self._released)
        for key in ("<Return>", "<space>"):
            self.bind(key, lambda _e: self._command())

    def picture(self, image: Any) -> None:
        from PIL import ImageTk
        self._photo = ImageTk.PhotoImage(image, master=self)
        self._picture.configure(image=self._photo)

    def note(self, text: str, playing: bool) -> None:
        self._note.configure(text=text, foreground=theme.LINK if playing else theme.MUTED)

    def _pressed(self, _event: Any) -> None:
        self._down = True

    def _released(self, event: Any) -> None:
        pressed, self._down = self._down, False
        x, y = event.x_root - self.winfo_rootx(), event.y_root - self.winfo_rooty()
        if pressed and 0 <= x < self.winfo_width() and 0 <= y < self.winfo_height():       # 按住後移開再放：不開
            self._command()


class _TileGrid(ttk.Frame):
    """一樣寬的格子，照寬度決定一列放幾個（最多六個）。"""

    def __init__(self, parent: tk.Misc, least: int, gap: int) -> None:
        super().__init__(parent)
        self._least, self._gap, self._across = least, gap, 0
        self._tiles: list[GameTile] = []
        self.bind("<Configure>", lambda e: self._arrange(e.width))

    def add(self, tile: GameTile) -> None:
        self._tiles.append(tile)
        self._across = 0
        self._arrange(6 * (self._least + self._gap))

    def _arrange(self, width: int) -> None:
        across = max(2, min(6, (width + self._gap) // (self._least + self._gap)))
        if across == self._across:
            return
        self._across = across
        for n, tile in enumerate(self._tiles):
            line, place = divmod(n, across)
            tile.grid(row=line, column=place, sticky="nsew", pady=(self._gap if line else 0, 0),
                      padx=(self._gap * place // across, self._gap * (across - 1 - place) // across))
        for n in range(6):
            self.columnconfigure(n, weight=int(n < across), uniform="tiles" if n < across else "")


def _pictures_row(page: ttk.Frame) -> None:
    """遊戲圖片的下載狀況(romance/assets.py:閒置時背景下載)與「立即下載」。全部到齊就收起這一列。"""
    from .romance import assets
    if not assets.missing():
        return
    row = ttk.Frame(page)
    row.pack(fill="x", pady=(8, 0))
    button = ttk.Button(row, text="立即下載圖片", width=12)
    button.pack(side="left")
    label = ttk.Label(row, text="", style="Note.TLabel", justify="left")
    label.pack(side="left", padx=10)

    def now() -> None:
        job = assets.downloader()
        if job is not None:
            job.boost("button")
        show()

    def show() -> None:
        have, total = assets.progress()
        if have >= total:
            row.destroy()
            return
        job = assets.downloader()
        if job is not None and job.stuck:
            how = "暫時抓不到（網路），稍後會自動再試"
        elif job is not None and job.boosted:
            how = "下載中…"
        else:
            how = "電腦閒置時會自動在背景下載，不影響看診"
        label.configure(text=f"戀愛遊戲圖片 {have}／{total} 張：{how}。\n還沒下載好也能玩，先用簡化畫面。")

    def tick() -> None:
        try:
            if not row.winfo_exists():
                return
            show()
            if row.winfo_exists():
                row.after(3000, tick)
        except Exception:  # noqa: BLE001 — 視窗關掉了
            logging.debug("[遊戲圖片] 狀態列更新停止", exc_info=True)

    button.configure(command=now)
    tick()
