"""小蟎的三個視窗：毛囊小窩（佈置房間）、衣櫃（點圖試穿）、圖鑑與毛囊家族（使用者 2026-12-24）。"""
from __future__ import annotations

import random
import tkinter as tk
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from tkinter import ttk
from typing import Any

from .. import ui_layout
from .. import ui_theme as theme
from . import catalog, furniture, living, model, nature, nest, sprites, talk
from .shelf import Entry, Shelf

_TICK_MS = 140
_BEAT = 4                       # 家具每隔幾次動一下


def _wearing(worn: dict[str, str], stage: int = catalog.ADULT, variety: str = "cream", mood: str = "normal") -> sprites.Look:
    return sprites.Look(stage, variety, mood, hat=worn.get("hat", ""), cloth=worn.get("cloth", ""), feet=worn.get("feet", ""), acc=worn.get("acc", ""))


def _look(ctl: Any, pet: model.Pet, mood: str = "", **wear: str) -> sprites.Look:
    return _wearing(ctl.outfit_cache(pet) | wear, stage=pet.stage, variety=pet.variety,
                    mood=mood or ("sad" if pet.hungry else "happy" if pet.stage else "normal"))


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
    """在小窩裡走來走去的一隻；`asleep` 是毛囊家族裡在休息的。"""

    def __init__(self, pet: model.Pet, x: float, feet: int, asleep: bool) -> None:
        self.pet, self.x, self.feet, self.asleep = pet, x, feet, asleep
        self.goal, self.wait, self.frame, self.left = x, random.uniform(5, 25), 0, random.random() < .5
        self.happy = 0
        self.blink = False
        self.base = self.level = feet           # 平常走路時腳在第幾列、現在要走到第幾列（用家具時會走過去）
        self.use, self.there = "", False        # 要去用哪一件家具、已經到了沒有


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
        self.tabs = _Choices(body, {"furniture": "", "walls": ""}, "furniture", lambda: self._shelf(top=True))
        self.tabs.pack(anchor="w", pady=(0, fonts.px(10)))
        self.shelf = Shelf(body, fonts, self.pick, lines=2)
        self.shelf.pack(fill="both", expand=True)
        self._photos: dict[Any, Any] = {}
        self._drag: tuple[str, float, float] | None = None
        self._bubble = 0
        self._step = 0
        self._marks: list[tuple[int, float, float, int]] = []          # 飄著的小符號：（畫布編號, x, y, 還剩幾格時間）
        self._light = furniture.light_at(ctl._now().hour)
        away = [p for p in self.state.family if p.stage > 0][:3]
        places = nest.spread(len(self.state.pets))
        self.residents = [_Resident(p, places[n], nest.FEET + n % 2, False) for n, p in enumerate(self.state.pets)]
        self.residents += [_Resident(p, 24 + n * 60, 50, True) for n, p in enumerate(away)]
        self.room.bind("<Button-1>", self._press)
        self.room.bind("<B1-Motion>", self._pull)
        self.room.bind("<ButtonRelease-1>", self._drop)
        self.room.bind("<Double-Button-1>", lambda e: self._away(self._thing_at(e)))
        self.room.bind("<Button-3>", lambda e: self._away(self._thing_at(e)))
        self.draw()
        self._shelf()
        self._timer = self.win.after(_TICK_MS, self._tick)
        self.win.bind("<Destroy>", lambda e: self._closed() if e.widget is self.win else None, add="+")

    def _today(self) -> date:
        return self.ctl.today()

    def _closed(self) -> None:
        self.win.after_cancel(self._timer)
        self.ctl.save()

    # ── 家具 ──
    def pick(self, thing_id: str) -> None:
        if self.tabs.value.get() == "walls":
            nest.set_wall(self.state, thing_id)
        elif not nest.take_away(self.state, thing_id):
            nest.put(self.state, thing_id)
        self._changed()

    def _away(self, thing_id: str) -> None:
        self._drag = None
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
                    self._drag = tag[6:], x - event.x, y - event.y
                    return

    def _pull(self, event: Any) -> None:
        if self._drag is None:
            return
        name, dx, dy = self._drag
        spot = nest.move(self.state, name, round((event.x + dx) / self.k), round((event.y + dy) / self.k) - 2)
        if spot:
            self.room.coords(f"thing:{name}", spot[0] * self.k, (spot[1] + 2) * self.k)
            self._shine(name, *spot)
            for one in self.residents:
                if one.use == name:
                    self._leave(one)
            self._stack()

    def _drop(self, _event: Any) -> None:
        if self._drag is not None:
            self._drag = None
            self.ctl.mark()

    # ── 陪伴 ──
    def pat(self, resident: _Resident) -> None:
        pet = resident.pet
        if resident.asleep:
            self._say(resident, "呼…（在休息）")
            return
        view = self.ctl.views.get(pet.id)
        if view is not None and not self.state.hidden:
            self.ctl.pat(view, "head")
        else:
            model.record_pat(self.state, pet, self._today())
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
        taken = {other.use for other in self.residents if other is not one}
        one.use = living.choose(self.state.nest["items"], taken, one.pet.nature, self._light)
        if spot := self._spot(one):
            one.goal, one.level, _left = spot
        else:
            one.goal = random.uniform(14, furniture.ROOM_W - 14)

    def _arrive(self, one: _Resident) -> None:
        pace = nature.BY_ID[one.pet.nature].pace
        if not one.use:
            one.wait = random.uniform(15, 50) * pace
            return
        spot = self._spot(one)
        if spot is None:
            self._leave(one)
            return
        one.x, one.feet, one.left = spot
        one.there, one.wait = True, random.uniform(60, 130) * (1.6 if living.USES[one.use].mood == "sleep" else 1)
        if not self._bubble and random.random() < .4:
            self._say(one, living.USES[one.use].line)

    def _leave(self, one: _Resident) -> None:
        if one.there:
            one.wait = min(one.wait, 1)
        one.use, one.there, one.level = "", False, one.base

    def _liven(self) -> None:
        """魚游、時鐘走、電玩和聖誕樹閃：換那一張圖。"""
        now, used = self.ctl._now(), {one.use for one in self.residents if one.there and living.USES[one.use].way in (living.IN, living.PEEK)}
        for name, _x, _y in self.state.nest["items"]:
            beat = furniture.beat_of(name, self._step // _BEAT, now.hour, now.minute)
            if beat >= 0 and name not in used:
                self.room.itemconfigure(f"thing:{name}", image=self._photo(("thing", name, self._light, beat), furniture.lit_picture(name, self._light, beat)))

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
    def _photo(self, key: Any, image: Any) -> Any:
        from PIL import Image, ImageTk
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
            cv.create_image(x * k, (y + 2) * k, anchor="s", tags=f"thing:{name}",
                            image=self._photo(("thing", name, self._light), furniture.lit_picture(name, self._light)))
            cv.create_image(0, 0, anchor="nw", tags=("glow", f"glow:{name}"))
            self._shine(name, x, y)
        for n, one in enumerate(self.residents):
            cv.create_image(0, 0, anchor="s", tags=f"pet:{n}")
            self._place(n, one)
        self._liven()
        self._stack()

    def _shine(self, name: str, x: int, y: int) -> None:
        """窗戶照進來的陽光、晚上檯燈的光，跟著家具走。"""
        spot = furniture.glow_spot(name, self._light, x, y)
        if spot is not None:
            self.room.itemconfigure(f"glow:{name}", image=self._photo(("glow", name, self._light), spot[0]))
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
            self.room.itemconfigure(tag, image=self._photo((one.use, look, self._light, beat), living.inside(one.use, look, self._light, beat)))
            self.room.coords(tag, round(one.x * self.k), (one.feet + 2) * self.k)
            return
        if use and use.hop:                                                     # 跳舞：左右轉、跳一下
            one.left ^= self._step % 12 == 0
        self.room.itemconfigure(tag, image=self._photo((look, one.left), furniture.grounded(nest.cells(look, one.left))))
        self.room.coords(tag, round(one.x * self.k), (one.feet + 1 - hop) * self.k)

    def _stack(self) -> None:
        self.room.tag_lower("glow")
        self.room.tag_lower("wall")
        order = [(nest.depth(row), f"thing:{row[0]}") for row in self.state.nest["items"]]
        deep = {row[0]: row[2] for row in self.state.nest["items"]}
        order += [((2, max(one.feet, deep.get(one.use, 0)) + .5 if one.there else one.feet), f"pet:{n}") for n, one in enumerate(self.residents)]   # 用家具的畫在前面
        for _depth, tag in sorted(order):
            self.room.tag_raise(tag)
        for tag in ("mark", "bubble"):
            if self.room.find_withtag(tag):
                self.room.tag_raise(tag)

    def _shelf(self, top: bool = False) -> None:
        today, state = self._today(), self.state
        for kind, things, name in (("furniture", furniture.THINGS, "家具"), ("walls", furniture.WALLS, "背景")):
            self.tabs.buttons[kind].configure(text=f"{name} {sum(state.has(kind, t.id) for t in things)}/{len(things)}")
        kind = self.tabs.value.get()
        entries = []
        for thing in furniture.THINGS if kind == "furniture" else furniture.WALLS:
            picture = furniture.picture(thing.id) if kind == "furniture" else _swatch(thing.id)
            if state.has(kind, thing.id):
                on = nest.placed(state.nest, thing.id) if kind == "furniture" else state.nest["wall"] == thing.id
                entries.append(Entry(thing.id, thing.name, ("擺出來了" if kind == "furniture" else "使用中") if on else "點一下擺出來" if kind == "furniture" else "點一下換上", picture, on))
            else:
                have = min(thing.need, thing.count(state, today))
                note = f"{thing.how}\n{have}/{thing.need}" if thing.need > 1 else thing.how
                entries.append(Entry(thing.id, thing.name, note, picture, locked=True, done=have / thing.need))
        self.shelf.fill(sorted(entries, key=lambda e: (e.locked, -e.done)), top=top)
        self.note.configure(text="家具可以拖到喜歡的位置，按右鍵收起來。點小蟎可以摸摸牠。")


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
        self.k = fonts.px(6)
        self.mirror = tk.Label(side, bd=0, width=sprites.GW * self.k, height=sprites.GH * self.k, background="#F8E9DF", image=tk.PhotoImage(master=self.win))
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
        self.slots = _Choices(right, dict(catalog.SLOT_NAMES), "hat", lambda: self.show(top=True))
        self.slots.pack(anchor="w", pady=(0, fonts.px(10)))
        self.shelf = Shelf(right, fonts, self.wear, tall=100, lines=2)
        self.shelf.pack(fill="both", expand=True)
        self.show()

    def _other(self) -> None:
        self.pet = next(p for p in self.pets if str(p.id) == self.whose.value.get())
        self.show()

    def show(self, top: bool = False) -> None:
        from PIL import Image, ImageTk
        pet, state = self.pet, self.state
        sprite = nest.cells(_look(self.ctl, pet, "happy"))
        stand = Image.new("RGB", (sprites.GW, sprites.GH), "#F8E9DF")
        stand.paste("#EFCDB9", (0, sprites.GH - 7, sprites.GW, sprites.GH))
        stand.paste(sprite, ((sprites.GW - sprite.width) // 2, sprites.GH - 2 - sprite.height), sprite)
        self._photo = ImageTk.PhotoImage(stand.resize((sprites.GW * self.k, sprites.GH * self.k), Image.Resampling.NEAREST), master=self.win)
        self.mirror.configure(image=self._photo)
        kind = nature.BY_ID[pet.nature]
        self.about.configure(text=f"{kind.name}，最喜歡{kind.likes_text}")
        self.hearts.configure(text=f"{talk.hearts(pet.bond)}  Lv{talk.bond_level(pet.bond)}")
        self.name_var.set(pet.name)
        slot = self.slots.value.get()
        if pet.stage == 0 and slot != "hat":
            self.shelf.fill([], top=True)
            self.about.configure(text="還是蛋，只能戴帽子。")
            return
        worn, seen = pet.outfit.get(slot, ""), self.ctl.outfit_cache(pet).get(slot, "")
        entries = [Entry("", "不穿", "穿著節日服裝" if seen and not worn else "", nest.cells(_look(self.ctl, pet, **{slot: ""})), not worn)]
        for item in catalog.ALL_ITEMS:
            if item.slot == slot:
                have = state.has("items", item.id)
                entries.append(Entry(item.id, item.name, "穿著" if item.id == worn else "" if have else item.unlock,
                                     nest.cells(_look(self.ctl, pet, **{slot: item.id})), item.id == worn, not have))
        self.shelf.fill(sorted(entries, key=lambda e: e.locked), top=top)

    def wear(self, item_id: str) -> None:
        """點一下就穿上，再點一下脫掉。"""
        slot = self.slots.value.get()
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

class DexDialog:
    def __init__(self, ctl: Any) -> None:
        self.ctl, self.state = ctl, ctl.state
        self.win, self.fonts, body = _window(ctl, "小蟎圖鑑", 900, 680)
        fonts, (have, total) = self.fonts, model.dex_progress(self.state)
        head = ttk.Frame(body)
        head.pack(fill="x", pady=(0, fonts.px(10)))
        _label(head, fonts, 19, bold=True, text="小蟎圖鑑").pack(side="left")
        _label(head, fonts, 14, quiet=True, text=f"已收集 {have} / {total}").pack(side="left", padx=(fonts.px(12), 0), pady=(fonts.px(4), 0))
        self.tabs = _Choices(body, {"varieties": "品種", "stages": "成長", **catalog.SLOT_NAMES, "foods": "食物", "family": "毛囊家族"}, "varieties", self.show)
        self.tabs.pack(anchor="w", pady=(0, fonts.px(10)))
        self.shelf = Shelf(body, fonts, None, wide=186, tall=92, lines=4)
        self.family = ui_layout.ScrollArea(body)
        self.show()

    def show(self) -> None:
        kind = self.tabs.value.get()
        shown, other = (self.family, self.shelf) if kind == "family" else (self.shelf, self.family)
        other.pack_forget()
        shown.pack(fill="both", expand=True)
        if kind == "family":
            self._family()
        else:
            self.shelf.fill(self._entries(kind), top=True)

    def _entries(self, kind: str) -> list[Entry]:
        has, adult = self.state.has, catalog.ADULT
        if kind == "varieties":
            return [Entry(v.id, v.name if has(kind, v.id) else "？？？", v.how.rstrip("。") + (f"\n{v.fact.rstrip(chr(12290))}" if v.fact and has(kind, v.id) else ""),
                          nest.cells(sprites.Look(stage=adult, variety=v.id)), locked=not has(kind, v.id)) for v in catalog.VARIETIES]
        if kind == "stages":
            return [Entry(str(n), (s.name + (f"（{s.legs} 對腳）" if s.legs else "")) if has(kind, n) else "？？？", s.fact if has(kind, n) else "",
                          nest.cells(sprites.Look(stage=n)), locked=not has(kind, n)) for n, s in enumerate(catalog.STAGES)]
        if kind == "foods":
            return [Entry(f.id, f.name if has(kind, f.id) else "？？？", f"出現：{f.unlock}" + (f"\n{f.fact}" if f.fact and has(kind, f.id) else ""),
                          nest.small(f.rows), locked=not has(kind, f.id)) for f in catalog.FOODS]
        return [Entry(i.id, i.name, f"解鎖：{i.unlock}", nest.cells(_wearing({kind: i.id}, mood="happy" if kind != "acc" else "normal")),
                      locked=not has("items", i.id)) for i in catalog.ALL_ITEMS if i.slot == kind]

    def _family(self) -> None:
        body, fonts, state = self.family.body, self.fonts, self.state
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
            self.swap = _Choices(line, {str(p.id): p.name for p in state.pets}, str(state.pets[0].id), lambda: None)
            self.swap.pack(side="left")
        for n, pet in enumerate(state.family):
            self._row(pet, "帶出來", lambda n=n: self._bring(n), True)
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
        _label(row, fonts, 13, quiet=True, text=f"{kind}・{nature.BY_ID[pet.nature].name}").pack(side="left", padx=(fonts.px(10), 0))
        ttk.Label(row, text=talk.hearts(pet.bond), font=fonts.get(13), foreground="#B5525F", padding=0).pack(side="left", padx=(fonts.px(12), 0))
        ttk.Button(row, text=text, command=command, state="normal" if enabled else "disabled").pack(side="right")

    def _send(self, pet_id: int) -> None:
        self._moved(model.send_to_family(self.state, pet_id))

    def _bring(self, index: int) -> None:
        swap = int(self.swap.value.get()) if len(self.state.pets) >= catalog.MAX_ON_SCREEN else None
        self._moved(model.bring_out(self.state, index, swap))

    def _moved(self, done: bool) -> None:
        if done:
            self.ctl.mark()
            if self.ctl.enabled:
                self.ctl._sync_views()
        self._family()
