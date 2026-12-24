"""休閒模式最上面那張卡片：小蟎現在的樣子、心情、還要吃幾餐長大，和常用的幾顆按鈕。"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from tkinter import ttk
from typing import Any, NamedTuple

from .. import ui_theme as theme
from . import catalog, model, sprites, talk

_LOOK_EVERY_MS = 3000
_AIR, _SKIN, _DEEP, _HAIR = "#F8F0EA", "#EFD3C2", "#E3BBA5", "#6B4B3E"


class Words(NamedTuple):
    kind: str           # 「抹茶蟎」「若蟲」
    mood: str
    goal: str           # 下一個目標，後面接進度條
    done: int
    need: int
    can_feed: bool


def words(state: model.PetState, pet: model.Pet, now: datetime) -> Words:
    can_feed, label = model.feed_status(state, now)
    when = label.partition("（")[2].rstrip("）")
    if not state.enabled or state.hidden:
        mood = "在毛囊裡休息。" + ("打開右邊的開關，牠就會出來。" if not state.enabled else "點桌面右下角的小毛孔叫牠回來。")
    elif pet.hungry:
        mood = f"肚子餓了。{'現在可以餵。' if can_feed else when + '。'}"
    else:
        mood = f"心情很好，{when}。" if not can_feed else f"等著吃{when}。"
    if pet.stage >= catalog.ADULT:
        return Words(catalog.VARIETY_BY_ID[pet.variety].name, mood, f"再 {catalog.LAY_EVERY - pet.adult_meals} 餐生下一顆蛋",
                     pet.adult_meals, catalog.LAY_EVERY, can_feed and state.enabled)
    eaten = sum(stage.need for stage in catalog.STAGES[:pet.stage]) + pet.growth
    need = sum(stage.need for stage in catalog.STAGES)
    return Words(catalog.STAGES[pet.stage].name, mood, f"再 {need - eaten} 餐長成蟲", eaten, need, can_feed and state.enabled)


def scene(pets: list[tuple[sprites.Look, bool]], width: int, height: int, scale: int, chosen: int) -> tuple[Any, list[tuple[int, int]]]:
    """皮膚的小風景和站在上面的小蟎；回傳圖和每一隻的左右範圍。"""
    from PIL import Image, ImageDraw
    big = 3
    image = Image.new("RGB", (width * big, height * big), _AIR)
    draw = ImageDraw.Draw(image)
    ground = height * 0.74

    def at(*values: float) -> list[float]:
        return [v * big for v in values]

    draw.ellipse(at(-width * .25, ground, width * 1.25, ground + height * 1.4), fill=_SKIN)
    draw.ellipse(at(-width * .25, ground + height * .13, width * 1.25, ground + height * 1.6), fill=_DEEP)
    for place, tall, lean in ((.07, .5, .03), (.95, .66, -.05), (.885, .36, -.02)):              # 毛囊和毛
        x, y = width * place, ground + height * .06
        draw.ellipse(at(x - scale * 2, y - scale * .7, x + scale * 2, y + scale * .7), fill="#C99680")
        top = x + width * lean, y - height * tall
        draw.polygon(at(x - scale * .55, y, x + scale * .55, y, *top), fill=_HAIR)
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    spans, count = [], len(pets)
    for n, (look, mirrored) in enumerate(pets):
        sprite = sprites.render(look)
        sprite = sprite.mirrored() if mirrored else sprite
        cells = Image.new("RGBA", (sprite.w, sprite.h))
        cells.putdata([(0, 0, 0, 0) if c is None else (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16), 255) for c in sprite.px])
        box = cells.getbbox() or (0, 0, 1, 1)
        cells = cells.crop(box).resize(((box[2] - box[0]) * scale, (box[3] - box[1]) * scale), Image.Resampling.NEAREST)
        middle = round(width * (.12 + .76 * (n + .5) / count))
        feet = round(ground + height * .1)
        if count > 1 and n == chosen:
            ImageDraw.Draw(image).rounded_rectangle((middle - scale * 8, feet + scale * 3, middle + scale * 8, feet + scale * 4), scale, fill=_HAIR)
        image.paste(cells, (middle - cells.width // 2, feet - cells.height), cells)
        spans.append((middle - cells.width // 2, middle + cells.width // 2))
    return image, spans


class PetCard(ttk.Frame):
    """`pet` 是 `DeskPetController`；這台電腦開不起來時是 None。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, pet: Any, shown: tk.BooleanVar | None, on_toggle: Callable[[], None]) -> None:
        super().__init__(parent, style="Card.TFrame", padding=fonts.px(14))
        self._fonts, self._pet, self._chosen = fonts, pet, 0
        self._seen: Any = None
        self._spans: list[tuple[int, int]] = []
        self._timer = ""
        self._size = fonts.px(380), fonts.px(168)
        self._scene = tk.Label(self, bd=0, width=self._size[0], height=self._size[1], background=_AIR, image=tk.PhotoImage(master=self))
        self._scene.grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, fonts.px(24)))
        self._scene.bind("<ButtonRelease-1>", self._choose)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        head = ttk.Frame(self)
        head.grid(row=0, column=1, sticky="new", pady=(fonts.px(6), 0))
        self._name = ttk.Label(head, font=fonts.get(19, bold=True), padding=0)
        self._name.pack(side="left")
        self._kind = ttk.Label(head, font=fonts.get(14), foreground=theme.MUTED, padding=0)
        self._kind.pack(side="left", padx=(fonts.px(10), 0), pady=(fonts.px(4), 0))
        self._hearts = ttk.Label(head, font=fonts.get(13), foreground="#B5525F", padding=0)
        self._hearts.pack(side="left", padx=(fonts.px(12), 0), pady=(fonts.px(4), 0))
        switch = ttk.Checkbutton(head, style="Switch.TCheckbutton", command=on_toggle, state="normal" if pet else "disabled")
        if shown is not None:
            switch.configure(variable=shown)
        switch.pack(side="right")
        ttk.Label(head, text="放在桌面上", font=fonts.get(13), foreground=theme.MUTED, padding=0).pack(side="right", padx=(0, fonts.px(8)))

        body = ttk.Frame(self)
        body.grid(row=1, column=1, sticky="nsew", pady=(fonts.px(6), 0))
        self._mood = ttk.Label(body, font=fonts.get(14), padding=0)
        self._mood.pack(anchor="w")
        line = ttk.Frame(body)
        line.pack(anchor="w", pady=(fonts.px(12), 0))
        self._bar = tk.Canvas(line, width=fonts.px(220), height=fonts.px(8), highlightthickness=0, background=theme.SURFACE)
        self._bar.pack(side="left")
        self._goal = ttk.Label(line, font=fonts.get(13), foreground=theme.MUTED, padding=0)
        self._goal.pack(side="left", padx=(fonts.px(12), 0))
        row = ttk.Frame(body)
        row.pack(anchor="w", side="bottom", pady=(0, fonts.px(4)))
        self._feed = ttk.Button(row, text="餵食", style="Primary.TButton", command=self._feed_now)
        self._wardrobe = ttk.Button(row, text="換衣服", command=lambda: pet.open_wardrobe(self._current().id))
        self._dex = ttk.Button(row, text="圖鑑", command=lambda: pet.open_dex())
        for button in (self._feed, self._wardrobe, self._dex):
            button.pack(side="left", padx=(0, fonts.px(8)))
            button.state(["!disabled" if pet else "disabled"])
        if pet is None:
            self._name.configure(text="小蟎")
            self._mood.configure(text="這台電腦的桌面寵物沒有啟動。")
        self.bind("<Map>", lambda _e: self._look())
        self.bind("<Destroy>", lambda e: self._stop() if e.widget is self else None)

    def _current(self) -> model.Pet:
        pets = self._pet.state.pets
        return pets[min(self._chosen, len(pets) - 1)]

    def _choose(self, event: Any) -> None:
        for n, (left, right) in enumerate(self._spans):
            if left <= event.x <= right:
                self._chosen = n
                self.show()

    def _feed_now(self) -> None:
        self._pet.feed()
        self.show()

    def _look(self) -> None:
        """看得到這一頁時每隔一下更新；換到別頁就停。"""
        self._stop()
        self.show()
        if self.winfo_viewable():
            self._timer = self.after(_LOOK_EVERY_MS, self._look)

    def _stop(self) -> None:
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = ""

    def show(self) -> None:
        if self._pet is None or not self._pet.state.pets:
            return
        state, pet = self._pet.state, self._current()
        now = words(state, pet, self._pet._now())
        looks = [(sprites.Look(stage=p.stage, variety=p.variety, mood="sad" if p.hungry else "happy" if p.stage else "normal",
                               **{k: v for k, v in self._pet.outfit_cache(p).items() if k in ("hat", "cloth", "feet", "acc")}), n % 2 == 1)
                 for n, p in enumerate(state.pets)]
        have, total = model.dex_progress(state)
        seen = (now, looks, self._chosen, pet.name, pet.bond, have, total)
        if seen == self._seen:
            return
        self._seen = seen
        from PIL import ImageTk
        picture, self._spans = scene(looks, *self._size, max(2, round((6, 4, 3)[min(len(looks), 3) - 1] * self._fonts.factor)), self._chosen)
        self._photo = ImageTk.PhotoImage(picture, master=self)
        self._scene.configure(image=self._photo)
        self._name.configure(text=pet.name)
        self._kind.configure(text=now.kind)
        self._hearts.configure(text=talk.hearts(pet.bond))
        self._mood.configure(text=now.mood)
        self._goal.configure(text=now.goal)
        self._dex.configure(text=f"圖鑑 {have}/{total}")
        self._feed.state(["!disabled" if now.can_feed else "disabled"])
        width, tall = self._fonts.px(220), self._fonts.px(8)
        self._bar.delete("all")
        theme.rounded(self._bar, 0, 0, width, tall, tall / 2, theme.SELECTED)
        if now.done:
            theme.rounded(self._bar, 0, 0, max(tall, width * now.done / now.need), tall, tall / 2, "#C98468")
