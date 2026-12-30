"""小蟎旅行在桌面上的樣子：看診時捲著睡、不說話；看完診站起來等你看牠帶了什麼（使用者 2026-12-27）。

規則在 `trips`，內容在 `trip_book`，畫在 `trip_art`。和其他寵物視窗一樣不搶焦點，熱鍵時由 GUARD 藏起來。
"""
from __future__ import annotations

import logging
import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING, Any

from ..platform_win import set_no_activate, toplevel_hwnd
from ..ui_theme import plain_points
from . import life, lines, model, quirks, trip_art, trip_book, trips
from .meals import clock_slot
from .overlay import GUARD

if TYPE_CHECKING:
    import random

FONT = "Microsoft JhengHei UI"
PILLOW_SECS = 4.0                                           # 點被子：枕頭露出來幾秒
_STANDS = 10 * 60.0                                         # 站著等你看多久；之後東西收著，選單和圖鑑都看得到
_NAP_AWAY = 20 * 60.0                                       # 沒填診間的電腦：一趟多久


class FindCard:
    """帶回來的那一樣，放大給你看；點一下收起來。"""

    K = 5

    def __init__(self, ctl: Any, found: trips.Find, who: tuple[int, str, dict[str, str]], anchor_x: float, anchor_top: float) -> None:
        from PIL import Image, ImageTk
        self.win = tk.Toplevel(ctl.root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.win.configure(bg="#fffdf6")
        picture = trip_art.show(found.kind, found.id, who, found.season)
        wide = picture.width * self.K
        self._photo = ImageTk.PhotoImage(picture.resize((wide, picture.height * self.K), Image.Resampling.NEAREST), master=self.win)
        cv = tk.Canvas(self.win, width=wide + 20, height=10, bg="#fffdf6", highlightthickness=1, highlightbackground="#b9a48f", bd=0, cursor="hand2")
        cv.pack()
        cv.create_image(10, 10, image=self._photo, anchor="nw")
        y = 10 + picture.height * self.K + 10
        name = cv.create_text(11, y, text=found.title, font=(FONT, plain_points(cv, 12), "bold"), fill="#3a2820", anchor="nw")
        day = found.day.replace("-", "/")
        where = cv.create_text(wide + 9, y + 3, text=f"{trip_book.PLACE[found.place].name}　{day}", font=(FONT, plain_points(cv, 9)), fill="#8d7767", anchor="ne")
        if cv.bbox(where)[0] < cv.bbox(name)[2] + 6:              # 有季節的名字比較長：地方和日期放到下一行
            cv.itemconfigure(where, anchor="nw")
            cv.coords(where, 11, y + 24)
            y += 18
        y += 28
        for text, colour in ((found.text, "#4f3c31"), (trips.again_line(found), "#8d7767")):
            if text:
                item = cv.create_text(11, y, text=text, font=(FONT, plain_points(cv, 10.5)), fill=colour, anchor="nw", width=wide - 2)
                y = cv.bbox(item)[3] + 6
        height = y + 6
        cv.configure(height=height)
        cv.bind("<Button-1>", lambda _e: ctl.close_find())
        left, top, right, _bottom = ctl._wa
        x = int(min(max(left + 4, anchor_x - wide / 2 - 10), right - wide - 26))
        self.win.geometry(f"{wide + 22}x{height + 2}+{x}+{int(max(top + 4, anchor_top - height - 8))}")
        self.win.deiconify()
        self.win.update_idletasks()
        set_no_activate(self.win)
        self.hwnd = toplevel_hwnd(self.win)
        GUARD.register(self.hwnd)

    def destroy(self) -> None:
        GUARD.unregister(self.hwnd)
        try:
            self.win.destroy()
        except tk.TclError:
            pass


class TripMixin:
    """混進 `DeskPetController`：什麼時候安靜、誰出門、回來怎麼給你看。"""

    root: Any
    state: model.PetState
    views: dict[int, Any]
    rng: random.Random
    _has_rooms: bool
    _wa: tuple[int, int, int, int]
    _now: Callable[[], datetime]
    today: Callable[[], Any]
    mark: Callable[[], None]
    wake_fast: Callable[[], None]
    outfit_cache: Callable[[Any], dict[str, str]]
    remove_ball: Callable[[], None]
    clear_toys: Callable[[], None]
    _end_hide: Callable[[bool | None], None]
    _joke_sign_off: Callable[..., None]

    quiet = False                                           # 看診中：捲著睡，不閒聊
    find_card: FindCard | None = None
    _alone_from = 0.0                                       # 沒填診間：從什麼時候開始算
    _alone_back = 0.0                                       # 那一趟什麼時候回來

    # ── 誰、什麼時候 ──
    def _traveller(self) -> Any:
        """去旅行的是第一隻長出腳的。"""
        return next((v for v in self.views.values() if v.pet.stage > 0), None)

    def _away(self) -> bool:
        return bool(self.state.trips["away"]) and self._traveller() is not None

    def _smelled(self) -> None:
        """看診中餵飯：被子掀開，吃完再出門。"""
        v = self._traveller()
        if self.quiet and v is not None and self._away():
            v.say(life.pick(self.state, lines.SMELL, self.rng), 3.0)

    def _trip_poll(self, now: datetime, running: set[int], sure: bool) -> None:
        """每次看門診進度後：開診就出門，看完就回來。`sure`：這一輪確定知道有沒有在看診。"""
        away = self.state.trips["away"]
        if running:
            if not self.quiet or not away:
                self._go_quiet(now)
            return
        if self._alone_back:
            return
        if self.quiet and not sure and clock_slot(now) == clock_slot(datetime.fromisoformat(away) if away else now):
            return                                          # 只是這一輪查不到，不算看完
        if away and not self.quiet and not sure and away[:10] == now.date().isoformat() and clock_slot(now) == clock_slot(datetime.fromisoformat(away)):
            return                                          # 剛開程式，還不知道看完了沒
        if self.quiet or away:
            self._come_home(now)

    def _alone_poll(self, mono: float) -> None:
        """沒填診間的電腦：開著一陣子就自己出門一趟。"""
        if self._alone_back:
            if mono >= self._alone_back or self._has_rooms:
                self._alone_back = 0.0
                self._alone_from = mono
                if not self._has_rooms:
                    self._come_home(self._now())
            return
        if self._has_rooms or not self._alone_from or self.state.hidden:
            self._alone_from = mono
        elif mono - self._alone_from >= trips.ALONE_AWAY and trips.alone_left(self.state, self.today()) > 0 and self._traveller() is not None:
            trips.went_alone(self.state, self.today())
            self._alone_back = mono + _NAP_AWAY
            self._go_quiet(self._now())

    def _go_quiet(self, now: datetime) -> None:
        if not self.quiet:                                  # 開診的那一刻收玩具；看診中你自己從選單拿的照樣陪你玩
            self.remove_ball()
            self.clear_toys()
            self._end_hide(None)                            # 捉迷藏玩到一半：安靜地出來，不算輸贏
        self.quiet = True
        if self._traveller() is not None and trips.leave(self.state, now):
            self.mark()
        for v in self.views.values():
            v.bubbles.clear()
            if v.state == "back":
                v.state, v.t = "idle", .5

    def _come_home(self, now: datetime) -> None:
        self.quiet = False
        self._joke_sign_off()
        for v in self.views.values():
            v.sign("")
            if v.state in ("curl", "pillow"):
                v.state, v.t, v.squash = "idle", 1.0, .2
        v = self._traveller()
        if v is None:
            return
        found = trips.come_back(self.state, v.pet.nature, now.date(), self.rng, quirks.of(v.pet, "place"))
        if found is None:
            return
        self.mark()
        if v.state in ("idle", "walk", "goto", "flop"):
            self._hold_out(v)
        been = found.place == quirks.of(v.pet, "place") and self.state.trips["count"] > 1
        line = (quirks.find(v.pet, "place", now.date()) if been else "") or trips.memory_line(self.state, now, clock_slot(now), self.rng) or life.pick(self.state, trips.BACK[v.pet.nature], self.rng)
        v.say(line, 4.0)
        self.wake_fast()

    # ── 看帶回來的東西 ──
    def _hold_out(self, v: Any) -> None:
        if trips.waiting(self.state) and not self.quiet:
            v.goal = None
            v.state, v.t, v.mood, v.mood_t = "back", _STANDS, "happy", 3.0

    def danced(self, v: Any) -> None:
        """跳完了：手上有東西的站好等你看。"""
        if v is self._traveller():
            self._hold_out(v)

    def show_find(self, v: Any) -> bool:
        """放大最新帶回來的那一樣。熱鍵進行中先不開。"""
        rows = trips.waiting(self.state)
        if not rows or self.state.hidden:
            return False
        self.close_find(again=False)
        _half, height = v.extent()
        with GUARD.admit() as ok:
            if not ok:
                return False
            try:
                pet = v.pet
                self.find_card = FindCard(self, rows[-1], (pet.stage, pet.variety, self.outfit_cache(pet)), v.x, v.y - height)
            except Exception:  # noqa: BLE001 — 畫不出來不能拖累寵物
                logging.debug("[桌面寵物] 明信片顯示失敗", exc_info=True)
                self.find_card = None
                return False
        trips.look_at(self.state)
        self.mark()
        return True

    def close_find(self, again: bool = True) -> None:
        if self.find_card is None:
            return
        card, self.find_card = self.find_card, None
        card.destroy()
        v = self._traveller()
        if v is None or not again:
            return
        if v.state == "back" and not trips.waiting(self.state):
            v.state, v.t, v.mood, v.mood_t = "idle", 1.0, "happy", 1.5
            v.emit("heart", 2)
            self.wake_fast()

    def _poke_quiet(self, v: Any) -> bool:
        """看診中點牠：去旅行的那一隻被子底下是枕頭；其他的繼續睡。點到了就是 True。"""
        if v.state == "back":
            return self.show_find(v)
        if v.state == "pillow":
            return True
        if v.state != "curl":
            return False
        if v is self._traveller() and self.state.trips["away"]:
            v.state, v.t = "pillow", PILLOW_SECS
            v.frame = int(self.rng.random() < .15)          # 偶爾塞反了
            v.say(trips.NOTE, PILLOW_SECS)
        else:
            v.emit("z", 2)
        self.wake_fast()
        return True

    def notice(self, v: Any, text: str, sign: str, secs: float = 3.0) -> None:
        """要讓你知道的事：看診中不說話，床邊立一塊小牌子。"""
        if v is None:
            return
        if self.quiet:
            v.sign(sign)
        else:
            v.say(text, secs)

    # ── 右鍵選單 ──
    def _trip_menu(self, menu: tk.Menu, v: Any) -> None:
        state, trip = self.state, tk.Menu(menu, tearoff=0, font=(FONT, 10))
        left = len(state.trips["waiting"])
        trip.add_command(label=f"看牠帶回來的東西（{left}）" if left else "沒有還沒看的東西", command=lambda: self.show_find(v), state="normal" if left else "disabled")
        trip.add_command(label=f"旅行收藏…（{len(state.trips['cards']) + len(state.trips['things'])}/{len(trip_book.CARDS) + len(trip_book.THINGS)}）", command=lambda: self.open_dex("trips"))
        trip.add_separator()
        wish = tk.StringVar(menu, state.trips["wish"])
        places = trips.open_places(max(1, state.trips["count"]))
        for place_id, name in [("", "讓牠自己決定"), *((p.id, f"建議下次去{p.name}") for p in places)]:
            trip.add_radiobutton(label=name, value=place_id, variable=wish, command=lambda p=place_id: self._wish(p))
        trip.add_separator()
        recall = tk.BooleanVar(menu, state.trips["recall"])
        trip.add_checkbutton(label="可以聊到我的事（只在這台電腦）", variable=recall, command=lambda: self._recall(recall.get()))
        trip._vars = wish, recall                           # type: ignore[attr-defined]  # 選單開著時不能被回收
        menu.add_cascade(label=f"旅行{f'（{left} 件還沒看）' if left else ''}", menu=trip)

    def _wish(self, place_id: str) -> None:
        self.state.trips["wish"] = place_id
        self.mark()

    def _recall(self, on: bool) -> None:
        trips.set_recall(self.state, on)
        self.mark()

    def open_dex(self, tab: str = "varieties") -> None:
        raise NotImplementedError

    def _trip_stop(self) -> None:
        self.close_find(again=False)
        self.quiet, self._alone_from, self._alone_back = False, 0.0, 0.0


def held(state: Any) -> tuple[str, ...]:
    """站著等你看時手上拿的那一樣。"""
    rows = trips.waiting(state)
    if not rows:
        return ()
    found = rows[-1]
    return trip_art.CARD_ROWS if found.kind == "card" else trip_book.THING[found.id].rows if found.kind == "thing" else trip_art.STORY_ROWS
