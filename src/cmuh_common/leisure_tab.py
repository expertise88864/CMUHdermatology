"""主程式的「休閒模式」頁：小蟎現況、繼續上次、今日挑戰、全部的遊戲（使用者 2026-12-24 定案的排法）。

主程式只呼叫 `build_leisure_tab`。遊戲怎麼開在 `game_launcher`，小圖在 `game_pictures`，小蟎的卡片在 `desk_pet/card.py`。
"""
from __future__ import annotations

import logging
import time
import tkinter as tk
from collections.abc import Callable
from datetime import date, datetime, timedelta
from tkinter import ttk
from typing import Any

from . import daily_plan, game_feats, game_records, game_saves, picture_store
from . import ui_theme as theme
from .desk_pet.card import PetCard
from .game_launcher import DAILY, GAMES, Launcher
from .ui_layout import PAGE_WIDTH, Columns, ScrollArea

GROUPS = (("牌類", ("bigtwo", "pickred", "sevens", "mahjong", "bridge")),
          ("棋類與益智", ("minesweeper", "gomoku", "xiangqi", "checkers", "sudoku", "nonogram")),
          ("故事與運氣", ("dinner", "romance", "dicepoker")))
MORE = ("deduction", "colorcard", "slots")                      # 平常收在最下面的「更多遊戲」（使用者 2026-12-27）
_LOOK_EVERY_MS = 3000
_REST_MS = 10                                                   # 上半頁出來後，隔多久放下面的遊戲
_RESUME_MOST = 3
_STRIP_DAYS = 14                                                # 今日挑戰下面那排小格：最近兩週
_FILLED = ("#EFEDEA", "#D6E7DA", "#AED2B8", "#7FBA90", "#529C69", "#2E7D46")      # 那天做完 0～5 題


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


def _median(values: list[float]) -> float:
    return sorted(values)[len(values) // 2]


def _span(seconds: float) -> str:
    """「不到 1 分鐘」「約 4 分鐘」。"""
    return "不到 1 分鐘" if seconds < 55 else f"約 {max(1, round(seconds / 60))} 分鐘"


def daily_words(game_id: str, note: str, today: date, days: dict[str, float], food: str = "", picture: str = "") -> str:
    """今日挑戰一列的說明：還沒做的寫你平常要多久，做完的寫今天得到什麼。`days` 是以前每一天花的秒數；只跟同樣難度的日子比。"""
    key = today.isoformat()
    before = [secs for day, secs in days.items() if day < key and secs > 0 and _note_of(game_id, day) == _note_of(game_id, key)]
    secs = days.get(key, 0.0)
    if not secs:
        return f"{note}，你平常{_span(_median(before))}" if len(before) >= 3 else note
    if food:
        return f"偷吃{food}的找到了"
    if picture:
        return f"畫出「{picture}」，收進畫冊"
    if len(before) >= 3 and 0 < secs < min(before):
        return "同樣難度裡最快的一次" if daily_plan.step(today) else "最近兩個月最快的一次"
    if len(before) >= 3 and 0 < secs < _median(before) * .9:
        return f"比平常快 {round(_median(before) - secs)} 秒" if _median(before) - secs < 90 else f"比平常快 {round((_median(before) - secs) / 60)} 分鐘"
    return f"這個月第 {sum(day[:7] == key[:7] for day in days)} 題"


def _note_of(game_id: str, day: str) -> str:
    try:
        return daily_plan.cards(date.fromisoformat(day))[game_id][0]
    except ValueError:                                          # 紀錄檔裡不像日期的
        return ""


class LeisurePage(ScrollArea):
    def __init__(self, parent: tk.Misc, pet: Any, shown: Any, on_toggle: Callable[[], None], scale: float) -> None:
        super().__init__(parent, PAGE_WIDTH, centered=True)
        self._fonts = fonts = theme.Fonts(self, scale)
        self._games = Launcher(parent, self._changed)
        self._timer = ""
        self._seen: Any = None
        self._playing: set[str] = set()
        self._records: dict[str, str] = {}
        self._wins: dict[str, int] = {}
        body = self.body
        PetCard(body, fonts, pet, shown, on_toggle).pack(fill="x")

        pair = Columns(body, least=420, gap=16)
        pair.pack(fill="x", pady=(fonts.px(16), 0))
        self._resume, _head = self._list_card(pair.add(), "繼續上次")
        self._daily, head = self._list_card(pair.add(), "今日挑戰")
        self._daily_note = ttk.Label(head, font=fonts.get(13), foreground=theme.MUTED, padding=0)
        self._daily_note.pack(side="right", pady=(fonts.px(3), 0))
        self._strip = tk.Canvas(self._daily.master, height=fonts.px(18), width=1, highlightthickness=0, background=theme.SURFACE)

        head = ttk.Frame(body)
        head.pack(fill="x", pady=(fonts.px(22), 0))
        ttk.Label(head, text="全部遊戲", font=fonts.get(17, bold=True), padding=0).pack(side="left")
        ttk.Label(head, text="玩到一半按 Esc 收起來，下次接著玩。", font=fonts.get(13), foreground=theme.MUTED, padding=0).pack(
            side="left", padx=(fonts.px(12), 0), pady=(fonts.px(3), 0))
        ttk.Button(head, text="戰績與成就", command=self._show_records).pack(side="right")
        self._tiles: dict[str, GameTile] = {}
        self._waiting = [game_id for _title, group in GROUPS for game_id in group]      # 小圖還沒放上去的
        self._rest = ttk.Frame(body, height=fonts.px(900))      # 先留位置，捲軸才不會跳
        self._rest.pack(fill="x")
        self._show()                                    # 先填好再排版面，只要排一次
        self.follow_wheel()
        self._soon = self.after_idle(self._first_look)
        self.bind("<Map>", lambda _e: self._look())
        self.bind("<Destroy>", lambda e: self._leave() if e.widget is self else None)

    # ── 一開始看到的先畫，下面的遊戲接著放 ──
    def _first_look(self) -> None:
        self.update_idletasks()
        self._soon = self.after(_REST_MS, self._add_games)

    def _leave(self) -> None:
        self._stop()
        self.after_cancel(self._soon)

    def _add_games(self) -> None:
        fonts = self._fonts
        for title, group in GROUPS:
            ttk.Label(self._rest, text=title, font=fonts.get(13), foreground=theme.MUTED, padding=0).pack(
                anchor="w", pady=(fonts.px(14), fonts.px(6)))
            grid = _TileGrid(self._rest, fonts.px(172), fonts.px(12))
            self._fill_grid(grid, group)
            grid.pack(fill="x")
        more = ttk.Frame(self._rest)
        more.pack(fill="x", pady=(fonts.px(16), 0))
        self._more = ttk.Button(more, command=self._toggle_more)
        self._more.pack(anchor="w")
        self._more_grid = _TileGrid(more, fonts.px(172), fonts.px(12))      # 打開才放遊戲進去
        self._toggle_more(False)
        _pictures_row(self._rest)
        self._next_picture()

    def _fill_grid(self, grid: _TileGrid, group: tuple[str, ...]) -> None:
        for game_id in group:
            self._tiles[game_id] = tile = GameTile(grid, self._fonts, GAMES[game_id].name, lambda g=game_id: self._games.open(g))
            grid.add(tile)
            self._write_note(game_id)

    def _toggle_more(self, show: bool | None = None) -> None:
        show = not self._more_grid.winfo_manager() if show is None else show
        self._more.configure(text="收起" if show else f"更多遊戲（{len(MORE)}）")
        if show:
            if MORE[0] not in self._tiles:
                self._fill_grid(self._more_grid, MORE)
                for game_id in MORE:
                    self._put_picture(game_id)
            self._more_grid.pack(fill="x", pady=(self._fonts.px(10), 0))
        else:
            self._more_grid.pack_forget()
        self.follow_wheel()

    def _list_card(self, column: ttk.Frame, title: str) -> tuple[ttk.Frame, ttk.Frame]:
        """一張卡片；回傳 (放每一列的地方, 標題那一行)。"""
        fonts = self._fonts
        box = ttk.Frame(column, style="Card.TFrame", padding=(fonts.px(18), fonts.px(14)))
        box.pack(fill="both", expand=True)
        head = ttk.Frame(box)
        head.pack(fill="x", pady=(0, fonts.px(6)))
        ttk.Label(head, text=title, font=fonts.get(17, bold=True), padding=0).pack(side="left")
        rows = ttk.Frame(box)
        rows.pack(fill="both", expand=True)
        return rows, head

    # ── 更新 ──
    def _next_picture(self) -> None:
        """小圖分批放，一次最多忙 15 毫秒左右，畫面不會卡住。"""
        end = time.monotonic() + 0.015
        while self._waiting and self.winfo_exists():
            self._put_picture(self._waiting.pop(0))
            if time.monotonic() > end:
                self._soon = self.after(5, self._next_picture)
                return

    def _put_picture(self, game_id: str) -> None:
        try:
            self._tiles[game_id].picture(picture_store.picture(game_id, self._fonts.factor * 0.94, _drawn))
        except Exception:  # noqa: BLE001 — 少一張圖還是可以玩
            logging.warning("[休閒模式] %s 的小圖畫不出來", game_id, exc_info=True)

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
                 if slot.split(":")[0] in GAMES and (slot.startswith(game_saves.CATCH_UP) or row["state"].get("day") in (None, "", today))]
        resume = [(slot, GAMES[slot.split(":")[0]].name, str(row["note"]), ago(row["at"], now)) for slot, row in saves[:_RESUME_MOST]]
        halfway = {slot for slot, _row in saves}
        history = game_records.daily_history(get_conf_path)
        daily = [(game_id, name, history[game_id].get(today, 0.0), slot in halfway) for game_id, (name, slot) in daily_plan.cards(now.date()).items()]
        records, wins = game_records.short(get_conf_path), game_records.wins(get_conf_path)
        seen = resume, daily, records, halfway, history, wins, today
        if seen == self._seen:
            return
        self._seen = seen
        self._fill_resume(resume)
        self._fill_daily(daily, history)
        self._fill_strip(history)
        self._playing, self._records, self._wins = {slot.split(":")[0] for slot in halfway}, records, wins
        for game_id in self._tiles:
            self._write_note(game_id)
        for rows in (self._resume, self._daily):
            self.follow_wheel(rows)

    def _write_note(self, game_id: str) -> None:
        playing = game_id in self._playing
        halfway = "看到一半" if game_id == "romance" else "下到一半"
        self._tiles[game_id].note(halfway if playing else self._records.get(game_id) or GAMES[game_id].note, playing,
                                  game_feats.DAN_NAMES[game_feats.dan(game_id, self._wins.get(game_id, 0))])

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

    def _fill_daily(self, rows: list[tuple[str, str, float, bool]], history: dict[str, dict[str, float]]) -> None:
        _clear(self._daily)
        done = sum(bool(row[2]) for row in rows)
        self._daily_note.configure(text="都做完了，明天換新的" if done == len(rows) else f"{done} / {len(rows)}" if done else "")
        for n, (game_id, name, seconds, halfway) in enumerate(rows):
            food, picture = _gains(game_id) if seconds else ("", "")
            line = self._line(self._daily, n, GAMES[game_id].name, daily_words(game_id, name, date.today(), history[game_id], food, picture))
            if seconds:
                ttk.Label(line, text=f"完成　{int(seconds) // 60}:{int(seconds) % 60:02d}" if seconds > 0 else "破案了" if game_id == "dinner" else "解開了", font=self._fonts.get(14),
                          foreground=theme.GOOD, padding=(0, self._fonts.px(6))).pack(side="right")
            else:
                ttk.Button(line, text="繼續" if halfway else "開始", command=lambda g=game_id: self._games.open(g, daily=True)).pack(side="right")

    def _fill_strip(self, history: dict[str, dict[str, float]]) -> None:
        """最近兩週每天做完幾題：一天一格，越多題越綠。空的日子就是空的，不提醒也不算連續。"""
        fonts, strip, today = self._fonts, self._strip, date.today()
        days = [(today - timedelta(back)).isoformat() for back in range(_STRIP_DAYS - 1, -1, -1)]
        counts = [sum(day in done for done in history.values()) for day in days]
        strip.delete("all")
        if not any(counts):
            strip.pack_forget()
            return
        side, gap = fonts.px(12), fonts.px(4)
        top = (int(strip["height"]) - side) / 2
        words = strip.create_text(0, top + side / 2, text="最近兩週", anchor="w", font=fonts.get(12.5), fill=theme.MUTED)
        left = strip.bbox(words)[2] + fonts.px(10)
        for n, count in enumerate(counts):
            x = left + n * (side + gap)
            theme.rounded(strip, x, top, x + side, top + side, fonts.px(3), _FILLED[min(count, len(_FILLED) - 1)], theme.MUTED if n == _STRIP_DAYS - 1 else "")
        month = sum(day[:7] == days[-1][:7] for done in history.values() for day in done)
        strip.create_text(left + _STRIP_DAYS * (side + gap) + fonts.px(6), top + side / 2, text=f"這個月 {month} 題", anchor="w", font=fonts.get(12.5), fill=theme.MUTED)
        strip.pack(fill="x", pady=(fonts.px(8), 0))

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

    def show_tile(self, tile: GameTile) -> None:
        """用鍵盤走到畫面外的格子時，捲到看得見。"""
        top = tile.winfo_rooty() - self.body.winfo_rooty()
        seen, room, whole = self._canvas.canvasy(0), self._canvas.winfo_height(), max(1, self.body.winfo_height())
        if top < seen or top + tile.winfo_height() > seen + room:
            self._canvas.yview_moveto(max(0, top - (room - tile.winfo_height()) / 2) / whole)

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


def _gains(game_id: str) -> tuple[str, str]:
    """今天做完的這一題得到什麼：(晚宴被偷吃的菜, 數織畫出來的圖)。"""
    from .paths import get_conf_path
    try:
        if game_id == "dinner":
            return game_records.dinner_food(get_conf_path, date.today().isoformat()), ""
        if game_id == "nonogram":
            from .tablegames import nonogram_pictures
            return "", nonogram_pictures.daily(date.today().isoformat(), daily_plan.nonogram_size(date.today())).name
    except Exception:  # noqa: BLE001 — 說不出來就照平常的說明
        logging.debug("[休閒模式] 今天得到的東西讀不出來", exc_info=True)
    return "", ""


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
        head = ttk.Frame(self)
        head.pack(fill="x", padx=fonts.px(8), pady=(fonts.px(8), 0))
        ttk.Label(head, text=title, font=fonts.get(15, bold=True), padding=0).pack(side="left")
        self._rank = ttk.Label(head, font=fonts.get(12), foreground="#80520F", padding=0)
        self._rank.pack(side="right", pady=(fonts.px(3), 0))
        self._pads = tuple((fonts.px(6), fonts.px(6) + sink, fonts.px(6), fonts.px(6) - sink) for sink in (0, 1))
        self._note = ttk.Label(self, font=fonts.get(12.5), foreground=theme.MUTED, padding=0)
        self._note.pack(anchor="w", padx=fonts.px(8), pady=(fonts.px(1), fonts.px(6)))
        for event, on in (("<Enter>", True), ("<Leave>", False), ("<FocusIn>", True), ("<FocusOut>", False)):
            self.bind(event, lambda _e, on=on: self.state(["active" if on else "!active"]))
        for part in (self, *self.winfo_children(), *head.winfo_children()):
            part.bind("<Button-1>", self._pressed)
            part.bind("<ButtonRelease-1>", self._released)
        for key in ("<Return>", "<space>"):
            self.bind(key, lambda _e: self._command())
        for key, way in (("<Left>", "left"), ("<Right>", "right"), ("<Up>", "up"), ("<Down>", "down")):
            self.bind(key, lambda _e, way=way: self._go(way))

    def picture(self, image: Any) -> None:
        from PIL import ImageTk
        if image.mode == "RGBA" and image.getextrema()[3][0] == 255:
            image = image.convert("RGB")                    # 沒有透明的地方：不透明的圖 Tk 畫得快很多
        self._photo = ImageTk.PhotoImage(image, master=self)
        self._picture.configure(image=self._photo)

    def note(self, text: str, playing: bool, rank: str = "") -> None:
        self._note.configure(text=text, foreground=theme.LINK if playing else theme.MUTED)
        self._rank.configure(text=rank)

    def _go(self, way: str) -> str:
        """方向鍵：移到旁邊那一格；上下可以走到另一類。"""
        page: Any = self.master
        while not isinstance(page, LeisurePage):
            page = page.master
        x, y = self.winfo_rootx() + self.winfo_width() / 2, self.winfo_rooty()
        dx, dy = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}[way]
        spots = [(tile.winfo_rootx() + tile.winfo_width() / 2 - x, tile.winfo_rooty() - y, tile) for tile in page._tiles.values()
                 if tile is not self and tile.winfo_viewable()]
        ahead = [(abs(right) * (1 if dx else 3) + abs(below) * (1 if dy else 9), tile) for right, below, tile in spots
                 if (right * dx > 1 and abs(below) < 2) or below * dy > 1]
        if ahead:
            tile = min(ahead, key=lambda one: one[0])[1]
            tile.focus_set()
            page.show_tile(tile)
        return "break"

    def _pressed(self, _event: Any) -> None:
        self._down = True
        self.configure(padding=self._pads[1])                        # 按下去沉一點

    def _released(self, event: Any) -> None:
        pressed, self._down = self._down, False
        self.configure(padding=self._pads[0])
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
