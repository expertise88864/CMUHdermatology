"""小蟎的三個視窗：毛囊小窩（佈置房間）、衣櫃（點圖試穿）、圖鑑與毛囊家族（使用者 2026-12-24）。"""
from __future__ import annotations

import random
import tkinter as tk
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from tkinter import ttk
from typing import Any, NamedTuple

from .. import ui_layout
from .. import ui_theme as theme
from . import (
    album,
    book,
    catalog,
    dig_book,
    fish_book,
    furniture,
    goals,
    guests,
    keepsakes,
    kin,
    living,
    model,
    nature,
    nest,
    newcomers,
    quirks,
    seasons,
    showcase,
    sprites,
    tales,
    talk,
    trip_art,
    trip_book,
    trip_map,
    trip_seasons,
)
from .album_view import AlbumBook
from .shelf import Entry, Shelf

_TICK_MS = 140
_ROWS = 30                      # 毛囊家族一次先放幾隻，其他的按了再放
_SEASON = "season:"             # 圖鑑裡季節明信片的代號開頭
_BEAT = 4                       # 家具每隔幾次動一下


def _wearing(worn: dict[str, str], stage: int = catalog.ADULT, variety: str = "cream", mood: str = "normal") -> sprites.Look:
    return sprites.Look(stage, variety, mood, hat=worn.get("hat", ""), cloth=worn.get("cloth", ""), feet=worn.get("feet", ""), acc=worn.get("acc", ""), back=worn.get("back", ""), mark=worn.get("mark", ""))


def _look(ctl: Any, pet: model.Pet, mood: str = "", **wear: str) -> sprites.Look:
    worn = ctl.outfit_cache(pet) if pet.id > 0 else pet.outfit                    # 客人穿自己的
    return _wearing(worn | wear, stage=pet.stage, variety=pet.variety,
                    mood=mood or ("sad" if pet.hungry else "happy" if pet.stage else "normal"))


def _visitor(guest: guests.Guest) -> model.Pet:
    """客人暫時的身分：只給畫面用，不放進存檔。"""
    return model.Pet(id=-1 - [*guests.GUESTS, *guests.LOCALS].index(guest), name=guest.name, stage=catalog.ADULT, variety=guest.variety, outfit=dict(guest.wear),
                     nature=guest.nature)


def _born(pet: model.Pet) -> str:
    """家族清單裡寫哪一天孵出來的。"""
    try:
        day = date.fromisoformat(pet.hatched_on)
    except ValueError:
        return ""
    return f"・{day.year}/{day.month}/{day.day} 孵出來"


def _label(parent: tk.Misc, fonts: theme.Fonts, size: float, *, bold: bool = False, quiet: bool = False, text: str = "") -> ttk.Label:
    return ttk.Label(parent, text=text, font=fonts.get(size, bold=bold), padding=0, foreground=theme.MUTED if quiet else theme.INK)


class _Choices(ttk.Frame):
    """一排幾選一的按鈕。"""

    def __init__(self, parent: tk.Misc, options: dict[str, str], chosen: str, changed: Callable[[], None]) -> None:
        super().__init__(parent)
        self.value = tk.StringVar(self, chosen)
        self.buttons = {}
        for key, text in options.items():
            self.buttons[key] = ttk.Radiobutton(self, text=text, value=key, variable=self.value, style="Choice.TRadiobutton", command=changed)
            self.buttons[key].pack(side="left", padx=(0, 6))


def _window(ctl: Any, title: str, width: int, height: int) -> tuple[Any, theme.Fonts, ttk.Frame]:
    window = ctl._dialog(title)
    window.configure(bg=theme.SURFACE)
    ui_layout.open_window(window, width, height, (min(width, 620), min(height, 460)))
    fonts = theme.Fonts(window)
    body = ttk.Frame(window, padding=fonts.px(18))
    body.pack(fill="both", expand=True)
    window.bind("<Escape>", lambda _e: window.destroy())
    return window, fonts, body


# ── 毛囊小窩 ──────────────────────────────────────────────────────────

class _Resident:
    """在小窩裡走來走去的一隻；`asleep` 是毛囊家族裡在休息的，`guest` 是今天來作客的。"""

    def __init__(self, pet: model.Pet, x: float, feet: int, asleep: bool, guest: guests.Guest | None = None) -> None:
        self.guest = guest
        self.pet, self.x, self.feet, self.asleep = pet, x, feet, asleep
        self.goal, self.wait, self.frame, self.left = x, random.uniform(5, 25), 0, random.random() < .5
        self.happy = 0
        self.blink = False
        self.base = self.level = feet           # 平常走路時腳在第幾列、現在要走到第幾列（用家具時會走過去）
        self.use, self.there = "", False        # 要去用哪一件家具、已經到了沒有
        self.curious = ""                       # 正要走去看的小東西


class NestWindow:
    def __init__(self, ctl: Any) -> None:
        self.ctl, self.state = ctl, ctl.state
        ctl.refresh_wins()
        self.win, self.fonts, body = _window(ctl, "毛囊小窩", 920, 760)
        fonts = self.fonts
        most = self.win.winfo_screenwidth() - fonts.px(80), (self.win.winfo_screenheight() - fonts.px(80)) // 2
        self.k = max(3, min(fonts.px(5.4), most[0] // furniture.ROOM_W, most[1] // furniture.ROOM_H))
        head = ttk.Frame(body)
        head.pack(fill="x", pady=(0, fonts.px(10)))
        _label(head, fonts, 19, bold=True, text="毛囊小窩").pack(side="left")
        _label(head, fonts, 14, quiet=True, text=f"一起生活第 {furniture.days(self.state, self._today())} 天").pack(
            side="left", padx=(fonts.px(12), 0), pady=(fonts.px(4), 0))
        self.room = tk.Canvas(body, width=furniture.ROOM_W * self.k, height=furniture.ROOM_H * self.k, highlightthickness=0, background=theme.HAIRLINE)
        self.room.pack()
        self.note = _label(body, fonts, 13, quiet=True)
        self.note.pack(anchor="w", pady=(fonts.px(8), fonts.px(12)))
        self.tabs = _Choices(body, {"furniture": "", "small": "", "walls": ""}, "furniture", lambda: self._shelf(top=True))
        self.tabs.pack(anchor="w", pady=(0, fonts.px(10)))
        self.shelf = Shelf(body, fonts, self.pick, lines=2)
        self.shelf.pack(fill="both", expand=True)
        self._photos: dict[Any, Any] = {}
        self._drag: tuple[str, float, float] | None = None
        self._from: tuple[int, int] = 0, 0                             # 從哪裡按下去的：沒拖動就是「點一下」
        self._told = ""                                                # 說明列現在講的是哪件小東西
        self._bubble = 0
        self._step = 0
        self._marks: list[tuple[int, float, float, int]] = []          # 飄著的小符號：（畫布編號, x, y, 還剩幾格時間）
        self._light = furniture.light_at(ctl._now().hour)
        self._season = seasons.scene(ctl.today())
        away = nest.resting(self.state, ctl.today())
        places = nest.spread(len(self.state.pets))
        self.residents = [_Resident(p, places[n], nest.FEET + n % 2, False) for n, p in enumerate(self.state.pets)]
        self.residents += [_Resident(p, 24 + n * 60, 50, True) for n, p in enumerate(away)]
        came = guests.bring(self.state, self._today())
        self._news = "　".join(f"{one.guest.name}帶了「{one.gift.name}」來。" for one in came)
        if came:
            ctl.mark()
        if guest := guests.visiting(self.state, self._today()):
            self.residents.append(_Resident(_visitor(guest), furniture.ROOM_W - 26, nest.FEET - 4, False, guest))
            _label(head, fonts, 14, text=f"今天{guest.name}來作客").pack(side="right", pady=(fonts.px(4), 0))
            ctl.welcome(guest)
        self.room.bind("<Button-1>", self._press)
        self.room.bind("<B1-Motion>", self._pull)
        self.room.bind("<ButtonRelease-1>", self._drop)
        self.room.bind("<Double-Button-1>", self._twice)
        self.room.bind("<Button-3>", lambda e: self._away(self._thing_at(e)))
        self.draw()
        self._shelf()
        self._hung = self._frame()
        self._timer = self.win.after(_TICK_MS, self._tick)
        self.win.bind("<Destroy>", lambda e: self._closed() if e.widget is self.win else None, add="+")

    def _today(self) -> date:
        return self.ctl.today()

    def _frame(self) -> tuple[bool, str]:
        """相框有沒有擺出來、裡面是哪一張。"""
        return nest.placed(self.state.nest, album.FRAME), (album.hanging(self.state) or {}).get("key", "")

    def _closed(self) -> None:
        self.win.after_cancel(self._timer)
        self.ctl.save()

    # ── 家具 ──
    def pick(self, thing_id: str) -> None:
        self._told = thing_id if self.tabs.value.get() == "small" else ""
        if self.tabs.value.get() == "walls":
            nest.set_wall(self.state, thing_id)
        elif not nest.take_away(self.state, thing_id):
            nest.put(self.state, thing_id)
        self._changed()

    def _away(self, thing_id: str) -> None:
        self._drag, self._told = None, ""
        if thing_id and nest.take_away(self.state, thing_id):
            self._changed()

    def _changed(self) -> None:
        self.ctl.mark()
        for one in self.residents:
            if one.use and not nest.placed(self.state.nest, one.use):
                self._leave(one)
        self.draw()
        self._shelf()

    def _thing_at(self, event: Any) -> str:
        for item in reversed(self.room.find_overlapping(event.x, event.y, event.x, event.y)):
            for tag in self.room.gettags(item):
                if tag.startswith("thing:"):
                    return tag[6:]
        return ""

    def _press(self, event: Any) -> None:
        for item in reversed(self.room.find_overlapping(event.x, event.y, event.x, event.y)):
            for tag in self.room.gettags(item):
                if tag.startswith("pet:"):
                    self.pat(self.residents[int(tag[4:])])
                    return
                if tag.startswith("thing:"):
                    x, y = self.room.coords(item)
                    self._drag, self._from = (tag[6:], x - event.x, y - event.y), (event.x, event.y)
                    return

    def _twice(self, event: Any) -> None:
        """連點兩下收起家具；小東西點一下是看說明，剛點完就拖也不能收掉。"""
        name = self._thing_at(event)
        if name and nest.is_small(name):
            self._press(event)
        else:
            self._away(name)

    def _pull(self, event: Any) -> None:
        if self._drag is None or abs(event.x - self._from[0]) + abs(event.y - self._from[1]) < 4:
            return
        self._from = -99, -99                                   # 開始拖了
        name, dx, dy = self._drag
        riders = nest.riders(self.state, name)
        if nest.move(self.state, name, round((event.x + dx) / self.k), round((event.y + dy) / self.k) - 2):
            self._follow([name, *riders])
            for one in self.residents:
                if one.use == name:
                    self._leave(one)
            self._stack()

    def _follow(self, names: list[str]) -> None:
        """這幾件搬到存檔裡現在的位置。"""
        for name, x, y in self.state.nest["items"]:
            if name in names:
                self.room.coords(f"thing:{name}", x * self.k, (y + 2) * self.k)
                self._shine(name, x, y)

    def _drop(self, _event: Any) -> None:
        if self._drag is None:
            return
        name, moved, self._drag = self._drag[0], self._from == (-99, -99), None
        if not moved:
            self._tell(name)
            return
        nest.settle(self.state, name)
        self._relight()
        self._follow([name])
        self._stack()
        self.ctl.mark()

    def _tell(self, name: str) -> None:
        """點一下小東西：下面那行說它從哪裡來。"""
        self._told = name if nest.is_small(name) else ""
        self._hint()

    # ── 陪伴 ──
    @staticmethod
    def _last_games(guest: guests.Guest) -> dict[str, str]:
        """上次和這位牌友玩，誰贏；旅行認識的朋友沒有一起玩過。"""
        from .. import game_records, paths
        return {name: how for name, how in game_records.lasts(paths.get_conf_path, guest.name).items() if name in guest.games} if guest.games else {}

    def pat(self, resident: _Resident) -> None:
        pet = resident.pet
        if resident.asleep:
            self._say(resident, "呼…（在休息）")
            return
        if resident.guest:                                      # 客人：打個招呼，不算摸摸
            resident.happy, resident.wait = 12, max(16, resident.wait) if resident.there else 16
            self._float(resident, "note")
            self._say(resident, guests.said(resident.guest, self.state.wins, last=self._last_games(resident.guest)))
            return
        view = self.ctl.views.get(pet.id)
        if view is not None and not self.state.hidden:
            self.ctl.pat(view, "head")
        else:
            self.ctl.remember(model.record_pat(self.state, pet, self._today()))
            self.ctl.mark()
        resident.happy, resident.wait = 12, max(16, resident.wait) if resident.there else 16
        self._float(resident, "heart")
        kind = nature.BY_ID[pet.nature]
        said = kind.glad if kind.likes == "pat" and random.random() < .5 else random.choice(kind.lines)
        self._say(resident, said.format(owner=self.state.owner) if pet.stage else "（蛋動了一下）")

    def _say(self, resident: _Resident, text: str) -> None:
        cv, fonts, k = self.room, self.fonts, self.k
        cv.delete("bubble")
        high = nest.cells(_look(self.ctl, resident.pet)).height
        words = cv.create_text(0, 0, text=text, font=fonts.get(14), fill=theme.INK, tags="bubble")
        x0, y0, x1, y1 = cv.bbox(words)
        x = min(max(resident.x * k, (x1 - x0) / 2 + fonts.px(16)), furniture.ROOM_W * k - (x1 - x0) / 2 - fonts.px(16))
        y = max((resident.feet - high) * k - fonts.px(20), (y1 - y0) / 2 + fonts.px(10))
        cv.coords(words, x, y)
        x0, y0, x1, y1 = cv.bbox(words)
        theme.rounded(cv, x0 - fonts.px(10), y0 - fonts.px(5), x1 + fonts.px(10), y1 + fonts.px(5), fonts.px(8), theme.SURFACE, "#4A2F24", tags="bubble")
        cv.tag_raise(words)
        self._bubble = 18

    def _tick(self) -> None:
        self._timer = self.win.after(_TICK_MS, self._tick)
        self._step += 1
        self._drift()
        if self._step % _BEAT == 0:
            self._liven()
        if self._drag is None and (light := furniture.light_at(self.ctl._now().hour)) != self._light:
            self._light = light
            self.draw()
        if self._drag is None and self._hung != (now := self._frame()):         # 圖鑑那邊換了照片，或多了一張新的
            self._hung = now
            self.draw()
            self._shelf()
        if self._bubble:
            self._bubble -= 1
            if not self._bubble:
                self.room.delete("bubble")
        for n, one in enumerate(self.residents):
            one.happy = max(0, one.happy - 1)
            one.blink = not one.blink and random.random() < .03                 # 偶爾眨一下眼睛
            if one.asleep or one.pet.stage == 0:
                continue
            before = one.feet, one.there
            if one.wait > 0:
                one.wait -= 1
                if one.wait <= 0:
                    self._set_off(one)
                elif one.there and self._step % 16 == n * 5 % 16:
                    self._float(one, living.USES[one.use].mark)
            elif abs(one.goal - one.x) < 1 and one.feet == one.level:
                self._arrive(one)
            else:
                if abs(one.goal - one.x) >= 1:
                    one.left = one.goal < one.x
                    one.x += -.7 if one.left else .7
                if self._step % 3 == 0:
                    one.feet += (one.level > one.feet) - (one.level < one.feet)
                one.frame ^= 1
            self._place(n, one)
            if before != (one.feet, one.there):
                self._stack()

    # ── 用家具 ──
    def _spot(self, one: _Resident) -> tuple[int, int, bool] | None:
        """站在哪裡用那件家具；家具剛被收走（另一個小窩視窗也能收）時是 None。"""
        for name, x, y in self.state.nest["items"]:
            if name == one.use:
                return living.spot(name, x, y, nest.cells(_look(self.ctl, one.pet)).width, one.x)
        return None

    def _set_off(self, one: _Resident) -> None:
        """想好下一步去哪裡：找一件沒有人在用的家具，或隨便走走。"""
        self._leave(one)
        one.wait = 0
        lying = [row for row in self.state.nest["items"] if nest.is_small(row[0]) and 14 < row[1] < furniture.ROOM_W - 14]
        if lying and random.random() < .25:                     # 走去看看某件小東西
            one.curious, one.goal, _y = random.choice(lying)
            return
        taken = {other.use for other in self.residents if other is not one}
        one.use = living.choose(self.state.nest["items"], taken, one.pet.nature, self._light, fond=quirks.of(one.pet, "spot") if one.guest is None else "")
        if spot := self._spot(one):
            one.goal, one.level, _left = spot
        else:
            one.goal = random.uniform(14, furniture.ROOM_W - 14)

    def _arrive(self, one: _Resident) -> None:
        pace = nature.BY_ID[one.pet.nature].pace
        if not one.use:
            one.wait = random.uniform(15, 50) * pace
            if one.curious and nest.placed(self.state.nest, one.curious):
                one.wait += 20
                if not self._bubble:
                    self._say(one, self._remark(one, one.curious))
            one.curious = ""
            return
        spot = self._spot(one)
        if spot is None:
            self._leave(one)
            return
        one.x, one.feet, one.left = spot
        one.there, one.wait = True, random.uniform(60, 130) * (1.6 if living.USES[one.use].mood == "sleep" else 1)
        if one.guest is None and one.use == quirks.of(one.pet, "spot") and (line := quirks.find(one.pet, "spot", self._today())):
            self._say(one, line)
            self.ctl.mark()
        elif not self._bubble and random.random() < .4:
            self._say(one, living.USES[one.use].line)

    def _remark(self, one: _Resident, name: str) -> str:
        """站在小東西前面說的一句。"""
        kind, _, item = name.partition(":")
        if kind == "gift":
            mine = one.guest is not None and one.guest.id == keepsakes.GIVER[item]
            return "你有擺出來耶" if mine else f"這是{guests.person(keepsakes.GIVER[item]).name}送的"
        if kind == "dig":
            return "這個很老了耶" if one.guest else random.choice(("這是我們一起挖的", "拼了好久", "輕輕摸就好"))
        where = trip_book.PLACE[trip_book.THING[item].place].name
        return f"這是{where}的耶" if one.guest else random.choice((f"我在{where}撿的", "這個是我選的", f"下次還想去{where}"))

    def _leave(self, one: _Resident) -> None:
        if one.there:
            one.wait = min(one.wait, 1)
        one.use, one.there, one.level, one.curious = "", False, one.base, ""

    def _liven(self) -> None:
        """魚游、時鐘走、電玩和聖誕樹閃：換那一張圖。"""
        now, used = self.ctl._now(), {one.use for one in self.residents if one.there and living.USES[one.use].way in (living.IN, living.PEEK)}
        for row in self.state.nest["items"]:
            beat = nest.beat_of(self.state.nest, row[0], self._step // _BEAT, now.hour, now.minute)
            if beat >= 0 and row[0] not in used:
                self._show(row, beat)

    def _show(self, row: list, beat: int = -1) -> None:
        """換上這件東西現在該有的圖；晚上在燈旁邊的比較亮。"""
        light = furniture.near_light([i for i in self.state.nest["items"] if i[0] != row[0] or row[0] == "feast"], row[1], row[2], self._light)
        self.room.itemconfigure(f"thing:{row[0]}", image=self._photo(("thing", row[0], light, beat), nest.shown(row, light, beat, season=self._season)))

    def _relight(self) -> None:
        """搬完家具：晚上誰照得到燈光會變。"""
        if self._light == furniture.NIGHT:
            for row in self.state.nest["items"]:
                if row[0] != album.FRAME:
                    self._show(row)
            self._liven()

    def _float(self, one: _Resident, mark: str) -> None:
        if not mark or one.pet.stage == 0:
            return
        body = nest.cells(_look(self.ctl, one.pet))
        x = one.x + (-1 if one.left else 1) * (body.width // 2 - 4)
        y = one.feet - body.height - 1
        item = self.room.create_image(x * self.k, y * self.k, anchor="s", tags="mark", image=self._photo(("mark", mark), living.floating(mark)))
        self._marks.append((item, x, y, 14))

    def _drift(self) -> None:
        """小符號慢慢往上飄，左右晃一下就消失。"""
        still = []
        for item, x, y, left in self._marks:
            if left:
                self.room.coords(item, round((x + (left // 3 % 2)) * self.k), round((y - .5) * self.k))
                still.append((item, x, y - .5, left - 1))
            else:
                self.room.delete(item)
        self._marks = still

    # ── 畫面 ──
    def _photo(self, key: Any, image: Any, ready: bool = False) -> Any:
        """`ready`：已經放大好了。"""
        from PIL import Image, ImageTk
        if ready and key not in self._photos:
            self._photos[key] = ImageTk.PhotoImage(image, master=self.win)
        if key not in self._photos:
            self._photos[key] = ImageTk.PhotoImage(image.resize((image.width * self.k, image.height * self.k), Image.Resampling.NEAREST), master=self.win)
        return self._photos[key]

    def draw(self) -> None:
        cv, k = self.room, self.k
        cv.delete("all")
        self._marks = []
        wall = self.state.nest["wall"]
        cv.create_image(0, 0, anchor="nw", image=self._photo(("wall", wall, self._light), furniture.lit_room(wall, self._light)), tags="wall")
        for name, x, y in self.state.nest["items"]:
            if name == album.FRAME:
                photo = album.hanging(self.state)
                shown = self._photo(("frame", photo and photo["key"], self._light), album.framed(photo, k, self._light), ready=True)
                cv.create_image(x * k, (y + 2) * k, anchor="s", tags=f"thing:{name}", image=shown)
            else:
                cv.create_image(x * k, (y + 2) * k, anchor="s", tags=f"thing:{name}")
                self._show([name, x, y])
            cv.create_image(0, 0, anchor="nw", tags=("glow", f"glow:{name}"))
            self._shine(name, x, y)
        for n, one in enumerate(self.residents):
            cv.create_image(0, 0, anchor="s", tags=f"pet:{n}")
            self._place(n, one)
        self._liven()
        self._stack()

    def _shine(self, name: str, x: int, y: int) -> None:
        """窗戶照進來的陽光、晚上檯燈的光，跟著家具走。"""
        hour = self.ctl._now().hour if name == "window" else 0
        spot = furniture.glow_spot(name, self._light, x, y, hour)
        if spot is not None:
            self.room.itemconfigure(f"glow:{name}", image=self._photo(("glow", name, self._light, hour), spot[0]))
            self.room.coords(f"glow:{name}", spot[1] * self.k, spot[2] * self.k)

    def _place(self, n: int, one: _Resident) -> None:
        walking = one.wait <= 0 and not one.asleep and one.pet.stage > 0
        use = living.USES[one.use] if one.there else None
        mood = "sleep" if one.asleep or one.blink and one.pet.stage else "happy" if one.happy else ""
        if use and not mood:
            mood = "normal" if use.mood == "chomp" and self._step // 5 % 3 else use.mood
        look = _look(self.ctl, one.pet, mood)
        if walking:
            look = replace(look, walk=True, frame=one.frame)
        tag, hop = f"pet:{n}", int(bool(use and use.hop and self._step // 3 % 2))
        if use and use.way in (living.IN, living.PEEK):
            beat = hop if use.hop else self._step // 12 % 2
            image, tucked = living.in_bed(look, self._light, beat, one.x, self._season) if one.use == "bed" else (living.inside(one.use, look, self._light, beat, self._season), False)
            self.room.itemconfigure(tag, image=self._photo((one.use, look, self._light, beat, tucked), image))
            self.room.coords(tag, round(one.x * self.k), (one.feet + 2) * self.k)
            return
        if use and use.hop:                                                     # 跳舞：左右轉、跳一下
            one.left ^= self._step % 12 == 0
        self.room.itemconfigure(tag, image=self._photo((look, one.left), furniture.grounded(nest.cells(look, one.left))))
        self.room.coords(tag, round(one.x * self.k), (one.feet + 1 - hop) * self.k)

    def _stack(self) -> None:
        self.room.tag_lower("glow")
        self.room.tag_lower("wall")
        order: list[tuple[Any, str]] = [(nest.depth(row, self.state.nest), f"thing:{row[0]}") for row in self.state.nest["items"]]
        deep = {row[0]: row[2] for row in self.state.nest["items"]}
        order += [((2, max(one.feet, deep.get(one.use, 0)) + .5 if one.there else one.feet, 0), f"pet:{n}") for n, one in enumerate(self.residents)]   # 用家具的畫在前面
        if self._drag is not None and nest.is_small(self._drag[0]):
            order.append(((9, 0, 0), f"thing:{self._drag[0]}"))                         # 手上拿著的在最前面
        for _depth, tag in sorted(order):
            self.room.tag_raise(tag)
        for tag in ("mark", "bubble"):
            if self.room.find_withtag(tag):
                self.room.tag_raise(tag)

    def _shelf(self, top: bool = False) -> None:
        today, state = self._today(), self.state
        for kind, things, name in (("furniture", furniture.THINGS, "家具"), ("walls", furniture.WALLS, "背景")):
            self.tabs.buttons[kind].configure(text=f"{name} {sum(state.has(kind, t.id) for t in things)}/{len(things)}")
        have = keepsakes.have(state)
        self.tabs.buttons["small"].configure(text=f"小東西 {len(have)}/{len(keepsakes.ALL)}")
        kind = self.tabs.value.get()
        if kind == "small":
            self._smalls(have, top)
            return
        entries = []
        for thing in furniture.THINGS if kind == "furniture" else furniture.WALLS:
            picture = furniture.picture(thing.id) if kind == "furniture" else _swatch(thing.id)
            if state.has(kind, thing.id):
                on = nest.placed(state.nest, thing.id) if kind == "furniture" else state.nest["wall"] == thing.id
                entries.append(Entry(thing.id, thing.name, ("擺出來了" if kind == "furniture" else "使用中") if on else "點一下擺出來" if kind == "furniture" else "點一下換上", picture, on))
            else:
                done = min(thing.need, thing.count(state, today))
                note = f"{thing.how}\n{done}/{thing.need}" if thing.need > 1 else thing.how
                entries.append(Entry(thing.id, thing.name, note, picture, locked=True, done=done / thing.need))
        self.shelf.fill(sorted(entries, key=lambda e: (e.locked, -e.done)), top=top)
        self._hint()

    def _smalls(self, have: dict[str, str], top: bool) -> None:
        """旅行撿的、朋友送的、挖出來的，最近拿到的在前面；還沒拿到的只說從哪裡來。"""
        entries = []
        for name in sorted(have, key=lambda n: have[n], reverse=True):
            on = nest.placed(self.state.nest, name)
            entries.append(Entry(name, keepsakes.find(name).name, "擺出來了" if on else keepsakes.origin(name), nest.small(keepsakes.find(name).rows), on))
        dug = self.state.life["play"]["dig"]["have"]
        for relic in dig_book.RELICS:
            if parts := dug.get(relic.id):
                entries.append(Entry(f"more:{relic.id}", "？？？", f"再挖 {dig_book.pieces(relic) - len(parts)} 片", nest.small(dig_book.so_far(relic, frozenset(parts))), locked=True,
                                     hint=nest.small(dig_book.so_far(relic, frozenset(parts))), done=len(parts) / dig_book.pieces(relic)))
        for place in trip_book.PLACES:
            left = sum(t.place == place.id and keepsakes.key("trip", t.id) not in have for t in trip_book.THINGS)
            if left:
                entries.append(Entry(f"more:{place.id}", "？？？", f"{place.name}還有 {left} 樣", nest.small(trip_art.STORY_ROWS), locked=True))
        for who in (*guests.GUESTS, *guests.LOCALS):
            left = sum(keepsakes.key("gift", g.id) not in have for g in keepsakes.GIFTS[who.id])
            if left and any(keepsakes.key("gift", g.id) in have for g in keepsakes.GIFTS[who.id]):
                entries.append(Entry(f"more:{who.id}", "？？？", f"{who.name}下次再帶", nest.small(trip_art.STORY_ROWS), locked=True))
        self.shelf.fill(entries, top=top)
        self._hint()

    def _hint(self) -> None:
        """下面那行字：剛點的小東西、朋友帶來的，不然就是怎麼操作。"""
        told = keepsakes.find(self._told) if self._told else None
        if told is not None:
            text = f"{told.name}（{keepsakes.origin(self._told)}）：{told.text}"
        elif self._news:
            text = f"{self._news}在下面的「小東西」裡，點一下就擺出來。"
        elif self.tabs.value.get() == "small":
            text = "小東西可以放在層板、展示櫃、書架、冰箱上，也可以放地上。點一下看它從哪裡來，按右鍵收起來。"
        else:
            text = "家具可以拖到喜歡的位置，按右鍵收起來。點小蟎可以摸摸牠。" + (
                "相框的照片在圖鑑的「相簿」裡換。" if nest.placed(self.state.nest, album.FRAME) else "")
        self.note.configure(text=text)


def _swatch(wall_id: str) -> Any:
    """背景的縮圖：房間中間的一段。"""
    return furniture.lit_room(wall_id, furniture.DAY).crop((108, 14, 168, 64)).convert("RGBA").resize((48, 40), 0)


# ── 衣櫃 ──────────────────────────────────────────────────────────────

class WardrobeDialog:
    def __init__(self, ctl: Any, pet_id: int) -> None:
        self.ctl, self.state = ctl, ctl.state
        self.win, self.fonts, body = _window(ctl, "小蟎的衣櫃", 900, 620)
        fonts = self.fonts
        self.pets = list(self.state.pets)
        self.pet = next((p for p in self.pets if p.id == pet_id), self.pets[0])
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        side = ttk.Frame(body)
        side.grid(row=0, column=0, sticky="ns", padx=(0, fonts.px(24)))
        self.whose = _Choices(side, {str(p.id): p.name for p in self.pets}, str(self.pet.id), self._other)
        if len(self.pets) > 1:
            self.whose.pack(anchor="w", pady=(0, fonts.px(10)))
        self.mirror = showcase.Showcase(side, fonts.px(5.4), self.state.nest["wall"])
        self.mirror.pack()
        self.about = _label(side, fonts, 13, quiet=True)
        self.about.pack(anchor="w", pady=(fonts.px(10), 0))
        self.hearts = ttk.Label(side, font=fonts.get(14), foreground="#B5525F", padding=0)
        self.hearts.pack(anchor="w", pady=(fonts.px(4), fonts.px(10)))
        self.name_var, self.owner_var = tk.StringVar(self.win), tk.StringVar(self.win, self.state.owner)
        for text, var, command in (("名字", self.name_var, self.rename), ("牠叫你", self.owner_var, self.set_owner)):
            line = ttk.Frame(side)
            line.pack(fill="x", pady=(0, fonts.px(8)))
            _label(line, fonts, 14, text=text).pack(side="left")
            ttk.Button(line, text="儲存", command=command).pack(side="right")
            field = ttk.Entry(line, textvariable=var, width=9)
            field.pack(side="right", padx=(0, fonts.px(8)))
            field.bind("<Return>", lambda _e, c=command: c())
        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="nsew")
        self.slots = _Choices(right, {**catalog.SLOT_NAMES, "set": "整套"}, "hat", lambda: self.show(top=True))
        self.slots.pack(anchor="w", pady=(0, fonts.px(10)))
        self.shelf = Shelf(right, fonts, self.wear, tall=100, lines=2, look=self.try_on)
        self.shelf.pack(fill="both", expand=True)
        self.show()

    def _other(self) -> None:
        self.pet = next(p for p in self.pets if str(p.id) == self.whose.value.get())
        self.show()

    def show(self, top: bool = False) -> None:
        pet, state = self.pet, self.state
        self.try_on(None)
        self.hearts.configure(text=f"{talk.hearts(pet.bond)}  Lv{talk.bond_level(pet.bond)}")
        self.name_var.set(pet.name)
        slot = self.slots.value.get()
        if pet.stage == 0 and slot != "hat":
            self.shelf.fill([], top=True)
            self.about.configure(text="還是蛋，只能戴帽子。")
            return
        if slot == "set":
            self.shelf.fill(self._sets(), top=top)
            return
        worn, seen = pet.outfit.get(slot, ""), self.ctl.outfit_cache(pet).get(slot, "")
        entries = [Entry("", "不穿", "穿著節日服裝" if seen and not worn else "", nest.cells(_look(self.ctl, pet, **{slot: ""})), not worn)]
        for item in catalog.ALL_ITEMS:
            if item.slot == slot:
                have, look = state.has("items", item.id), _look(self.ctl, pet, **{slot: item.id})
                entries.append(Entry(item.id, item.name, "穿著" if item.id == worn else "" if have else item.unlock,
                                     nest.cells(look), item.id == worn, not have, hint=None if have else showcase.only(look, slot)))
        self.shelf.fill(sorted(entries, key=lambda e: e.locked), top=top)

    def _sets(self) -> list[Entry]:
        """一次穿好幾件的搭配；還差哪幾件寫在下面。"""
        entries = []
        for n, (name, names) in enumerate(newcomers.SETS):
            have, look = len(book.owned(self.state, n)), _look(self.ctl, self.pet, **self._wear_of(n))
            on = all(self.pet.outfit.get(slot) == one for slot, one in self._wear_of(n).items())
            entries.append(Entry(f"set:{n}", name, "穿著" if on else "點一下整套穿上" if have == len(names) else f"有 {have}/{len(names)} 件", nest.cells(look), on, have < len(names),
                                 hint=None if have == len(names) else showcase.only(look, *self._wear_of(n))))
        return entries

    @staticmethod
    def _wear_of(n: int) -> dict[str, str]:
        return {catalog.ITEM_BY_ID[one].slot: one for one in newcomers.SETS[n][1]}

    def try_on(self, item_id: str | None) -> None:
        """滑鼠移到哪一件，左邊的小蟎就先穿給你看；移開變回來。還沒拿到的也能看。"""
        kind, slot = nature.BY_ID[self.pet.nature], self.slots.value.get()
        about = f"{kind.name}，最喜歡{kind.likes_text}"
        if slot == "set":
            n = int(item_id[4:]) if item_id else -1
            self.about.configure(text=book.set_words(self.state, n, "點一下全部穿上。") if item_id else about, wraplength=showcase.WIDE * self.fonts.px(5.4))
            self.mirror.show(_look(self.ctl, self.pet, "happy" if item_id else "", **(self._wear_of(n) if item_id else {})), hop=item_id is not None)
            return
        if item_id is not None:
            item = catalog.ITEM_BY_ID.get(item_id)
            about = "什麼都不戴" if item is None else f"試穿：{item.name}" + ("" if self.state.has("items", item_id) else "（還沒拿到）")
        self.about.configure(text=about)
        self.mirror.show(_look(self.ctl, self.pet, "" if item_id is None else "happy", **({} if item_id is None else {slot: item_id})), hop=item_id is not None)

    def wear(self, item_id: str) -> None:
        """點一下就穿上，再點一下脫掉。"""
        slot = self.slots.value.get()
        if slot == "set":
            wear = self._wear_of(int(item_id[4:]))
            off = all(self.pet.outfit.get(one) == name for one, name in wear.items())
            if all([model.set_outfit(self.state, self.pet, one, "" if off else name) for one, name in wear.items()]):
                self.ctl.mark()
                view = self.ctl.views.get(self.pet.id)
                if view is not None and not off:
                    view.say("一整套！好看嗎？", 1.8)
            self.show()
            return
        if model.set_outfit(self.state, self.pet, slot, "" if self.pet.outfit.get(slot) == item_id else item_id):
            self.ctl.mark()
            view = self.ctl.views.get(self.pet.id)
            if view is not None:
                view.say("好看嗎？", 1.6)
        self.show()

    def set_owner(self) -> None:
        if model.set_owner(self.state, self.owner_var.get()):
            self.ctl.mark()
            self.owner_var.set(self.state.owner)
            view = self.ctl.views.get(self.pet.id)
            if view is not None:
                view.say(f"知道了，{self.state.owner}！", 1.8)

    def rename(self) -> None:
        if model.rename(self.pet, self.name_var.get()):
            self.ctl.mark()
            self.name_var.set(self.pet.name)
            self.whose.buttons[str(self.pet.id)].configure(text=self.pet.name)


# ── 圖鑑與毛囊家族 ────────────────────────────────────────────────────

class _Card(NamedTuple):
    entry: Entry
    subject: Any                    # 大展示台上擺的：小蟎的樣子，或食物的圖
    how: str
    fact: str
    tag: str = ""                   # 名字下面的小字：哪一類
    way: goals.Way = goals.Way("")  # 還沒拿到的：做到哪裡了
    unseen: Any = None              # 還沒拿到時大展示台上擺什麼；沒有就是格子裡那一張


class DexDialog:
    """左邊大大地看一種，右邊是全部；還沒拿到的也能點，看怎麼得到。"""

    def __init__(self, ctl: Any, tab: str = "varieties") -> None:
        self.ctl, self.state = ctl, ctl.state
        ctl.remember()
        self.win, self.fonts, body = _window(ctl, "小蟎圖鑑", 1100, 800)
        fonts, (have, total) = self.fonts, model.dex_progress(self.state)
        head = ttk.Frame(body)
        head.pack(fill="x", pady=(0, fonts.px(12)))
        _label(head, fonts, 19, bold=True, text="小蟎圖鑑").pack(side="left")
        _label(head, fonts, 14, quiet=True, text=f"已收集 {have} / {total}").pack(side="left", padx=(fonts.px(12), 0), pady=(fonts.px(4), 0))
        bar = tk.Canvas(head, width=fonts.px(200), height=fonts.px(8), highlightthickness=0, background=theme.SURFACE)
        bar.pack(side="left", padx=(fonts.px(12), 0), pady=(fonts.px(4), 0))
        theme.rounded(bar, 0, 0, fonts.px(200), fonts.px(8), fonts.px(4), theme.SELECTED)
        if have:
            theme.rounded(bar, 0, 0, max(fonts.px(8), fonts.px(200) * have / total), fonts.px(8), fonts.px(4), "#C98468")
        self.next = _label(head, fonts, 14)
        self.next.pack(side="right", pady=(fonts.px(4), 0))
        self._nearest()
        group, tab = (tab, "items") if tab in catalog.SLOT_NAMES else ("all", tab)
        self.tabs = _Choices(body, {"varieties": "品種", "items": "服裝", "foods": "食物", "stages": "成長", "fish": "釣魚", "trips": "旅行", "album": "相簿", "tales": "故事", "family": "毛囊家族"}, tab, self.show)
        self.tabs.pack(anchor="w", pady=(0, fonts.px(14)))
        for kind, button in self.tabs.buttons.items():
            if kind not in ("album", "tales", "family"):
                got, every = self._count(kind)
                button.configure(text=f"{button.cget('text')} {got}/{every}")
        self.pages = ttk.Frame(body)
        self.pages.columnconfigure(1, weight=1)
        self.pages.rowconfigure(1, weight=1)
        side = ttk.Frame(self.pages)
        side.grid(row=0, column=0, rowspan=2, sticky="ns", padx=(0, fonts.px(24)))
        self.groups = {"varieties": _Choices(self.pages, {key: name for key, (name, _kinds) in book.KINDS.items()}, "all", self._regroup),
                       "items": _Choices(self.pages, {"all": "全部", **catalog.SLOT_NAMES, "set": "整套"}, group, self._regroup)}
        self.stage = showcase.Showcase(side, fonts.px(5.8), self.state.nest["wall"])
        self.stage.pack()
        self.stage.bind("<Button-1>", lambda _e: self._turn())
        self._subject: Any = None                             # 大展示台上的小蟎；點一下換姿勢
        self._turned = 0
        wide = showcase.WIDE * fonts.px(5.8)
        self.name = _label(side, fonts, 19, bold=True)
        self.name.pack(anchor="w", pady=(fonts.px(12), 0))
        self.tag, self.way, self.first = _label(side, fonts, 13, quiet=True), _label(side, fonts, 14), _label(side, fonts, 14, quiet=True)
        self.how, self.fact, self.who = _label(side, fonts, 14), _label(side, fonts, 14, quiet=True), _label(side, fonts, 14)
        self.way.configure(foreground="#A65F43")
        for line in (self.tag, self.how, self.way, self.fact, self.first, self.who):
            line.configure(wraplength=wide)
        self.who.configure(foreground="#B5525F")
        self.hang = ttk.Button(side, text="掛到小窩的牆上", command=self._hang)
        self.shelf = Shelf(self.pages, fonts, self.pick, wide=165, tall=128, lines=1, any_card=True)
        self.photos = AlbumBook(self.pages, fonts, self.pick)
        self.journeys = ttk.Frame(self.pages)
        room = min(fonts.px(660), self.win.winfo_width() - wide - fonts.px(60)) if self.win.winfo_width() > 400 else fonts.px(660)
        self.map = trip_map.TripMap(self.journeys, fonts, max(3, room // trip_map.WIDE), self._visit)
        self.map.pack(anchor="w")
        line = ttk.Frame(self.journeys)
        line.pack(fill="x", pady=(fonts.px(10), fonts.px(8)))
        self.kept = _Choices(line, {"found": "", "heard": ""}, "found", lambda: self._fill(top=True))
        self.kept.pack(side="left")
        self.wish = ttk.Button(line, command=self._wish)
        self.wish.pack(side="right")
        self.found = Shelf(self.journeys, fonts, self.pick, wide=118, tall=84, lines=0, any_card=True)
        self.notes = ui_layout.ScrollArea(self.journeys, widest=2000)
        self.stories = ui_layout.ScrollArea(self.pages, widest=2000)
        self.place = trip_map.last_place(self.state)
        self.family, self._shown = ui_layout.ScrollArea(body), _ROWS
        self.swap: _Choices | None = None                    # 滿了要和誰交換
        self.chosen: dict[str, str] = {}
        self.show()

    def _nearest(self) -> None:
        """右上角：最接近的下一格，點了就翻過去。"""
        best = goals.nearest(self.state, self.ctl.today())
        if best is None:
            return
        kind, name, way = best
        title = "還沒見過的品種" if kind == "varieties" else catalog.ITEM_BY_ID[name].name
        self.next.configure(text=f"最接近的：{title}　{way.short}", foreground=theme.LINK, cursor="hand2")
        self.next.bind("<Button-1>", lambda _e: self.open_at(kind, name))

    def open_at(self, kind: str, name: str) -> None:
        self.groups[kind].value.set("all")
        self.tabs.value.set(kind)
        self.chosen[kind] = name
        self.show()
        self.shelf.see(name)

    def _regroup(self) -> None:
        self._settle(self.tabs.value.get())
        self._fill(top=True)

    def _settle(self, kind: str) -> None:
        """選到的那一格不在這一組裡：換成這一組第一個拿到的。"""
        cards = self._cards(kind)
        if self.chosen.get(kind) not in [c.entry.id for c in cards]:
            self.chosen[kind] = next((c.entry.id for c in cards if not c.entry.locked), cards[0].entry.id)

    def _turn(self) -> None:
        if isinstance(self._subject, sprites.Look) and self._subject.stage == catalog.ADULT:
            self._turned += 1
            self.stage.show(book.turned(self._subject, self._turned), hop=True)

    def show(self) -> None:
        kind, fonts = self.tabs.value.get(), self.fonts
        shown, other = (self.family, self.pages) if kind == "family" else (self.pages, self.family)
        other.pack_forget()
        shown.pack(fill="both", expand=True)
        if kind == "family":
            self._family()
            return
        for name, part in (("album", self.photos), ("trips", self.journeys), ("tales", self.stories), ("", self.shelf)):
            if name == (kind if kind in ("album", "trips", "tales") else ""):
                part.grid(row=1, column=1, sticky="nsew")
            else:
                part.grid_remove()
        for name, choices in self.groups.items():
            if name == kind:
                choices.grid(row=0, column=1, sticky="w", pady=(0, fonts.px(10)))
            else:
                choices.grid_remove()
        if kind == "trips":
            self._visit(self.place)
            return
        cards = self._cards(kind)
        if kind in self.groups:
            self._settle(kind)
        if kind == "tales":                                                                     # 打開就看正在講的那一個
            self.chosen[kind] = next((c.entry.id for c in reversed(cards) if not c.entry.locked), cards[0].entry.id)
        self.chosen.setdefault(kind, next((c.entry.id for c in cards if not c.entry.locked), cards[0].entry.id))
        self._fill(top=True)

    # ── 旅行地圖 ──
    def _visit(self, place: str) -> None:
        """看一個地方：地圖下面換成那裡的收藏，左邊放一張帶回來過的。"""
        self.place = place
        cards = self._journeys(place)
        self.chosen["trips"] = next((c.entry.id for c in cards if not c.entry.locked), cards[0].entry.id)
        self._fill(top=True)

    def _wish(self) -> None:
        """建議下次去這裡；再按一次就是讓牠自己決定。"""
        book = self.state.trips
        book["wish"] = "" if book["wish"] == self.place else self.place
        self.ctl.mark()
        self._fill()

    def _travel(self, cards: list[_Card], top: bool) -> None:
        book, place, fonts = self.state.trips, trip_book.PLACE[self.place], self.fonts
        who = next((p for p in self.state.pets if p.stage), self.state.pets[0])
        self.map.show(self.state, self.place, _look(self.ctl, who, "happy" if who.stage else "normal"))
        stories = trip_book.STORIES[self.place]
        heard = [int(key.partition(":")[2]) for key in book["heard"] if key.partition(":")[0] == self.place]
        every = [c for c in cards if not c.entry.id.startswith(_SEASON)]                       # 季節的樣子是多的，不算進總數
        more = f"，季節 {len(cards) - len(every)}" if len(cards) > len(every) else ""
        self.kept.buttons["found"].configure(text=f"明信片和小東西 {sum(not c.entry.locked for c in every)}/{len(every)}{more}")
        self.kept.buttons["heard"].configure(text=f"聽來的事 {len(heard)}/{len(stories)}")
        known = book["count"] >= place.opens
        self.wish.configure(text="已經建議下次去這裡" if book["wish"] == self.place else "建議下次去這裡", state="normal" if known else "disabled")
        if self.kept.value.get() == "found":
            self.notes.pack_forget()
            self.found.pack(fill="both", expand=True)
            self.found.fill([c.entry._replace(on=c.entry.id == self.chosen["trips"]) for c in cards], top=top)
            return
        self.found.pack_forget()
        self.notes.pack(fill="both", expand=True)
        for child in self.notes.body.winfo_children():
            child.destroy()
        for n in heard:
            line = _label(self.notes.body, fonts, 14, text=f"「{stories[n]}」")
            line.pack(anchor="w", pady=fonts.px(4))
        left = len(stories) - len(heard)
        rest = f"還有 {left} 則沒聽過。" if heard and left else "" if heard else "還沒帶故事回來。" if known else f"第 {place.opens} 次出門會到這裡。"
        if rest:
            _label(self.notes.body, fonts, 13, quiet=True, text=rest).pack(anchor="w", pady=fonts.px(6))
        self.notes.follow_wheel()

    def pick(self, card_id: str) -> None:
        self.chosen[self.tabs.value.get()] = card_id
        self._fill()

    def _fill(self, top: bool = False) -> None:
        kind = self.tabs.value.get()
        cards, chosen = self._cards(kind), self.chosen[kind]
        if kind == "album":
            self.photos.fill(self.state.album, chosen, album.coming(self.state, self.ctl.today()))
        elif kind == "trips":
            self._travel(cards, top)
        elif kind == "tales":
            self._tell(cards)
        else:
            self.shelf.fill([c.entry._replace(on=c.entry.id == chosen) for c in cards], top=top)
        card = next(c for c in cards if c.entry.id == chosen)
        self._subject, self._turned = None if card.entry.locked else card.subject, 0
        self.stage.show((card.unseen or card.entry.hint) if card.entry.locked else card.subject, hop=True)
        turns = isinstance(self._subject, sprites.Look) and self._subject.stage == catalog.ADULT
        self.stage.configure(cursor="hand2" if turns else "")
        self.name.configure(text=card.entry.note if kind == "album" else card.entry.title)
        for label, text in ((self.tag, card.tag), (self.how, card.how), (self.way, card.way.text), (self.fact, card.fact),
                            (self.first, book.first(self.state, chosen) if kind == "varieties" else ""), (self.who, showcase.owners(self.state, kind, chosen))):
            label.configure(text=text)
            label.pack_forget()
            if text:
                label.pack(anchor="w", pady=(self.fonts.px(2 if label is self.tag else 8), 0))
        self.hang.pack_forget()
        if kind == "album" and self.state.has("furniture", album.FRAME):
            up = nest.placed(self.state.nest, album.FRAME) and (album.hanging(self.state) or {}).get("key") == chosen
            self.hang.configure(text="掛在小窩的牆上了" if up else "掛到小窩的牆上", state="disabled" if up else "normal")
            self.hang.pack(anchor="w", pady=(self.fonts.px(14), 0))

    def _tell(self, cards: list[_Card]) -> None:
        """講過的故事：每個標題下面是講過的那幾段，點標題在左邊看小圖。"""
        body, fonts, who = self.stories.body, self.fonts, tales.teller(self.state) or self.state.pets[0]
        for child in body.winfo_children():
            child.destroy()
        shown = [c for c in cards if not c.entry.locked]
        if not shown:
            _label(body, fonts, 14, quiet=True, text="還沒有開始講。一起生活兩個禮拜以後，沒有看診的時候，牠一天會講一小段。").pack(anchor="w")
        for card in reversed(shown):                                                            # 最新的在最上面
            n = next(n for n, t in enumerate(tales.TALES) if t.id == card.entry.id)
            count = tales.told(self.state, n)
            head = ttk.Frame(body)
            head.pack(fill="x", pady=(0, fonts.px(6)))
            title = _label(head, fonts, 16, bold=True, text=card.entry.title)
            title.pack(side="left")
            title.configure(cursor="hand2")
            title.bind("<Button-1>", lambda _e, one=card.entry.id: self.pick(one))
            _label(head, fonts, 13, quiet=True, text=card.fact).pack(side="left", padx=(fonts.px(10), 0), pady=(fonts.px(2), 0))
            for k in range(count):
                _label(body, fonts, 14, text=tales.part(self.state, who, n * tales.PARTS + k)).pack(anchor="w", pady=fonts.px(3))
            ttk.Frame(body, height=fonts.px(18)).pack()
        self.stories.follow_wheel()

    def _hang(self) -> None:
        if album.hang(self.state, self.chosen["album"]):
            self.ctl.mark()
            self._fill()

    def _count(self, kind: str) -> tuple[int, int]:
        """拿到幾樣、一共幾樣；只數數，不必先把每一張圖畫出來。"""
        if kind == "trips":
            book = self.state.trips
            return len(book["cards"]) + len(book["things"]), len(trip_book.CARDS) + len(trip_book.THINGS)
        if kind == "fish":
            return len(self._caught()), len(fish_book.FISH)
        every: list[Any] = {"varieties": [v.id for v in catalog.VARIETIES], "stages": list(range(len(catalog.STAGES))), "foods": [f.id for f in catalog.FOODS],
                            "items": [i.id for i in catalog.ALL_ITEMS]}[kind]
        return sum(bool(self.state.has(kind, one)) for one in every), len(every)

    def _caught(self) -> dict[str, list[int]]:
        caught: dict[str, list[int]] = self.state.life["play"]["fish"]["caught"]
        return caught

    def _cards(self, kind: str) -> list[_Card]:
        has, cards = self.state.has, []
        today = self.ctl.today()
        if kind == "varieties":
            for v in book.varieties(self.groups[kind].value.get()):
                have, seen = has(kind, v.id), book.waiting(v.id)
                way = goals.Way("") if have else goals.variety(self.state, v.id, today)
                cards.append(_Card(Entry(v.id, v.name if have else "？？？", v.kind if have else way.short or v.kind, book.variety(v.id) if have else seen, locked=not have, hint=seen, done=way.done),
                                   book.favourite(v.id), v.how, v.fact if have else "", v.kind, way, showcase.egg(v.id)))
        elif kind == "items" and self.groups[kind].value.get() == "set":
            for n, (name, names) in enumerate(newcomers.SETS):
                got = len(book.owned(self.state, n))
                seen = book.whole_set(n, got == len(names))
                cards.append(_Card(Entry(f"set:{n}", name, f"{got}/{len(names)} 件", seen, locked=got < len(names), hint=seen, done=got / len(names)), book.set_look(n), book.set_words(self.state, n), "",
                                   unseen=book.set_preview(n)))
        elif kind == "items":
            for i in book.items(self.groups[kind].value.get()):
                have, look = has(kind, i.id), book.item_look(i.id)
                seen, way = book.item(i.id, bool(have)), goals.Way("") if have else goals.item(self.state, i.id, today)
                cards.append(_Card(Entry(i.id, i.name, way.short or catalog.SLOT_NAMES[i.slot], seen, locked=not have, hint=seen, done=way.done), look,
                                   f"{'拿到的方法' if have else '怎麼拿到'}：{i.unlock}", "", catalog.SLOT_NAMES[i.slot], way, None if have else showcase.only(look, i.slot)))
        elif kind == "stages":
            for n, stage in enumerate(catalog.STAGES):
                have, seen = has(kind, n), book.stage(n, bool(has(kind, n)))
                cards.append(_Card(Entry(str(n), stage.name if have else "？？？", "", seen, locked=not have, hint=seen),
                                   sprites.Look(n), f"{stage.legs} 對腳" if stage.legs and have else "" if have else "把小蟎養大就會看到。", stage.fact if have else "", unseen=showcase.shade(nest.cells(sprites.Look(n)))))
        elif kind == "foods":
            for food in catalog.FOODS:
                have, image = has(kind, food.id), nest.small(food.rows)
                seen = book.food(food.id, bool(have))
                cards.append(_Card(Entry(food.id, food.name if have else "？？？", food.unlock if len(food.unlock) < 8 else "", seen, locked=not have, hint=seen),
                                   image, f"出現：{food.unlock}", food.fact if have else "", unseen=showcase.shade(image)))
        elif kind == "fish":
            for fish in fish_book.FISH:
                row, image, when = self._caught().get(fish.id), nest.small(fish.rows), fish_book.season_words(fish)
                seen = showcase.shade(image)
                cards.append(_Card(Entry(fish.id, fish.name if row else "？？？", f"最大 {row[1]} 微米" if row else when, image, locked=not row, hint=seen),
                                   image, f"{when}釣得到。" + ("要拉一陣子。" if fish.size == fish_book.BIG else ""), fish.line if row else "", f"釣過 {row[0]} 次，最大 {row[1]} 微米" if row else "", unseen=seen))
        elif kind == "trips":
            cards = self._journeys(self.place)
        elif kind == "tales":
            for n, tale in enumerate(tales.TALES):
                count, image = tales.told(self.state, n), nest.small(tale.rows)
                far = f"講到第 {count} 段，還有 {tales.PARTS - count} 段" if count < tales.PARTS else "講完了"
                cards.append(_Card(Entry(tale.id, tale.title if count else "？？？", "", image, locked=not count, hint=showcase.shade(image)), image, "", far if count else ""))
        elif kind == "album":
            soon = f"下一張：{album.coming(self.state, self.ctl.today())}"
            for photo in reversed(self.state.album):
                image, day = album.picture(photo), photo["day"].replace("-", "/")
                cards.append(_Card(Entry(photo["key"], day, photo["text"], image), image, day, soon))
        return cards

    def _journeys(self, only: str = "") -> list[_Card]:
        """旅行帶回來的：明信片，再來是小東西；`only` 是只看哪個地方。還沒去過的只看得到是哪裡。"""
        trip, cards = self.state.trips, []
        who = next((p for p in self.state.pets if p.stage), self.state.pets[0])
        looks = who.stage, who.variety, self.ctl.outfit_cache(who)
        for kind, items, have in (("card", trip_book.CARDS, trip["cards"]), ("thing", trip_book.THINGS, trip["things"])):
            for item in items:
                if only and item.place != only:
                    continue
                place, day = trip_book.PLACE[item.place], have.get(item.id, "")
                image = trip_art.show(kind, item.id, looks) if day else trip_art.unseen(item.place)
                name = item.title if isinstance(item, trip_book.Card) else item.name
                how = f"{place.name}　{day.replace('-', '/')}" if day else f"{place.name}，還沒帶回來過" if trip["count"] >= place.opens else f"{place.name}，還沒去過"
                cards.append(_Card(Entry(f"{kind}:{item.id}", name if day else "？？？", "", image, locked=not day, hint=image), image, how, item.text if day else ""))
                for season, seen in trip_seasons.had(trip, item.id) if kind == "card" and day else ():      # 帶回來過的季節樣子排在後面；沒帶回來的不留空格
                    view = trip_seasons.VIEW[f"{item.id}:{season}"]
                    image = trip_art.show(kind, item.id, looks, season)      # 格子不寬，名字只寫「春」不寫「春天」
                    cards.append(_Card(Entry(f"{_SEASON}{item.id}:{season}", trip_seasons.title(name, season)[:-1], "", image), image, f"{place.name}　{seen.replace('-', '/')}", view.line))
        return cards

    def _family(self) -> None:
        body, fonts, state = self.family.body, self.fonts, self.state
        chosen = self.swap.value.get() if self.swap is not None else ""
        self.swap = None
        for child in body.winfo_children():
            child.destroy()
        self._photos: list[Any] = []
        full = len(state.pets) >= catalog.MAX_ON_SCREEN
        _label(body, fonts, 15, bold=True, text=f"畫面上（{len(state.pets)}/{catalog.MAX_ON_SCREEN}）").pack(anchor="w", pady=(0, fonts.px(4)))
        for pet in state.pets:
            self._row(pet, "送回毛囊", lambda pid=pet.id: self._send(pid), len(state.pets) > 1)
        _label(body, fonts, 15, bold=True, text=f"在毛囊裡休息的（{len(state.family)}）").pack(anchor="w", pady=(fonts.px(16), fonts.px(4)))
        if full and state.family:
            line = ttk.Frame(body)
            line.pack(anchor="w", pady=(0, fonts.px(6)))
            _label(line, fonts, 13, quiet=True, text="畫面已滿 3 隻，帶出來時和這一隻交換：").pack(side="left")
            options = {str(p.id): p.name for p in state.pets}
            self.swap = _Choices(line, options, chosen if chosen in options else str(state.pets[0].id), lambda: None)      # 重畫後還是你選的那一隻
            self.swap.pack(side="left")
        rows = sorted(range(len(state.family)), key=lambda n: (state.family[n].stage == 0, -n))      # 養過的在前面，再來是蛋；新的先
        for n in rows[:self._shown]:
            self._row(state.family[n], "帶出來", lambda pid=state.family[n].id: self._bring(pid), True)
        if left := len(rows) - self._shown:
            if left > 0:
                ttk.Button(body, text=f"再看 {min(left, _ROWS)} 隻（還有 {left} 隻）", command=self._more).pack(anchor="w", pady=fonts.px(8))
        if not state.family:
            _label(body, fonts, 13, quiet=True, text="還沒有。成蟲每吃 8 餐會生一顆蛋，畫面滿了就會住進這裡。").pack(anchor="w")
        self.family.follow_wheel()

    def _row(self, pet: model.Pet, text: str, command: Callable[[], None], enabled: bool) -> None:
        from PIL import Image, ImageTk
        fonts = self.fonts
        row = ttk.Frame(self.family.body)
        row.pack(fill="x", pady=fonts.px(3))
        sprite = nest.cells(_look(self.ctl, pet, "normal"))
        k = fonts.px(2)
        self._photos.append(ImageTk.PhotoImage(sprite.resize((sprite.width * k, sprite.height * k), Image.Resampling.NEAREST), master=self.win))
        tk.Label(row, image=self._photos[-1], bd=0, width=fonts.px(76), height=fonts.px(56), background=theme.SURFACE).pack(side="left")
        kind = catalog.VARIETY_BY_ID[pet.variety].name if pet.stage == catalog.ADULT else catalog.STAGES[pet.stage].name
        _label(row, fonts, 15, bold=True, text=pet.name).pack(side="left", padx=(fonts.px(10), 0))
        _label(row, fonts, 13, quiet=True, text=f"{kind}・{nature.BY_ID[pet.nature].name}{_born(pet)}").pack(side="left", padx=(fonts.px(10), 0))
        ttk.Label(row, text=talk.hearts(pet.bond), font=fonts.get(13), foreground="#B5525F", padding=0).pack(side="left", padx=(fonts.px(12), 0))
        ttk.Button(row, text=text, width=8, command=command, state="normal" if enabled else "disabled").pack(side="right")
        if not pet.stage and kin.able(self.state):
            ttk.Button(row, text="誰來顧", command=lambda: self.ctl.ask_keepers(pet.id)).pack(side="right", padx=(0, fonts.px(8)))
        if pet.stage:
            ttk.Button(row, text="家族樹", command=lambda: self.ctl.open_tree(pet.id)).pack(side="right", padx=(0, fonts.px(8)))
            ttk.Button(row, text="小檔案", command=lambda: self.ctl.open_profile(pet.id)).pack(side="right", padx=(0, fonts.px(8)))

    def _more(self) -> None:
        self._shown += _ROWS
        self._family()

    def _send(self, pet_id: int) -> None:
        self._moved(model.send_to_family(self.state, pet_id))

    def _bring(self, pet_id: int) -> None:
        """視窗開著的時候桌面上可能已經換過：照編號找，不在了就只重畫。"""
        index = next((n for n, p in enumerate(self.state.family) if p.id == pet_id), -1)
        self._moved(model.bring_out(self.state, index, int(self.swap.value.get()) if self.swap is not None else None))

    def _moved(self, done: bool) -> None:
        if done:
            self.ctl.mark()
            if self.ctl.enabled:
                self.ctl._sync_views()
        self._family()
