"""休閒模式最上面那張卡片：小蟎現在的樣子、心情、還要吃幾餐長大，和常用的幾顆按鈕。"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from tkinter import ttk
from typing import Any, NamedTuple

from .. import ui_theme as theme
from . import album, catalog, furniture, guests, model, nature, nest, seasons, sprites, talk

_LOOK_EVERY_MS = 3000


class Words(NamedTuple):
    kind: str           # 「抹茶蟎・愛撒嬌」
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
    elif pet.stage == 0:
        mood = f"還是一顆蛋，再吃 {catalog.STAGES[0].need - pet.growth} 餐就孵出來。{'現在可以餵' if can_feed else when}。"
    elif pet.hungry:
        mood = f"肚子餓了。{'現在可以餵。' if can_feed else when + '。'}"
    else:
        mood = f"心情很好，{when}。" if not can_feed else f"等著吃{when}。"
    if pet.stage >= catalog.ADULT:
        egg = "毛囊家族住滿了，先不生蛋" if model.family_full(state) else f"再 {max(1, catalog.LAY_EVERY - pet.adult_meals)} 餐生下一顆蛋"
        return Words(f"{catalog.VARIETY_BY_ID[pet.variety].name}・{nature.BY_ID[pet.nature].name}", mood, egg,
                     pet.adult_meals, catalog.LAY_EVERY, can_feed and state.enabled)
    eaten = sum(stage.need for stage in catalog.STAGES[:pet.stage]) + pet.growth
    need = sum(stage.need for stage in catalog.STAGES)
    return Words(f"{catalog.STAGES[pet.stage].name}・{nature.BY_ID[pet.nature].name}", mood, f"再 {need - eaten} 餐長成蟲", eaten, need, can_feed and state.enabled)


def next_goal(state: model.PetState, now: datetime) -> str:
    """最接近的收集目標。"""
    goals = nest.goals(state, now.date())
    if not goals:
        return "小窩的東西都收集到了。"
    _kind, thing, have = goals[0]
    return f"下一件：{thing.name}　{thing.how}" + (f"（{have}/{thing.need}）" if thing.need > 1 else "")


class PetCard(ttk.Frame):
    """`pet` 是 `DeskPetController`；這台電腦開不起來時是 None。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, pet: Any, shown: tk.BooleanVar | None, on_toggle: Callable[[], None]) -> None:
        super().__init__(parent, style="Card.TFrame", padding=fonts.px(14))
        self._fonts, self._pet, self._chosen = fonts, pet, 0
        self._seen: Any = None
        self._spans: list[tuple[int, int]] = []
        self._timer = ""
        self._k = max(2, round(2.6 * fonts.factor))
        self._size = furniture.ROOM_W * self._k, furniture.ROOM_H * self._k
        self._scene = tk.Label(self, bd=0, width=self._size[0], height=self._size[1], background=theme.HAIRLINE, image=tk.PhotoImage(master=self))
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
        self._next = ttk.Label(body, font=fonts.get(13), foreground=theme.MUTED, padding=0)
        self._next.pack(anchor="w", pady=(fonts.px(8), 0))
        row = ttk.Frame(body)
        row.pack(anchor="w", side="bottom", pady=(0, fonts.px(4)))
        self._feed = ttk.Button(row, text="餵食", style="Primary.TButton", command=self._feed_now)
        self._nest = ttk.Button(row, text="小窩", command=lambda: pet.open_nest())
        self._wardrobe = ttk.Button(row, text="換衣服", command=lambda: pet.open_wardrobe(self._current().id))
        self._dex = ttk.Button(row, text="圖鑑", command=lambda: pet.open_dex())
        self._about = ttk.Button(row, text="小檔案", command=lambda: pet.open_profile(self._current().id))
        self._album = ttk.Button(row, text="相簿", command=lambda: pet.open_dex("album"))
        self._buttons = (self._feed, self._nest, self._wardrobe, self._about, self._dex, self._album)
        for button in self._buttons:
            button.state(["!disabled" if pet else "disabled"])
        self._in_a_row = 0
        self._line_up(9999)
        body.bind("<Configure>", lambda e: self._line_up(e.width))
        if pet is None:
            self._name.configure(text="小蟎")
            self._mood.configure(text="這台電腦的桌面寵物沒有啟動。")
        else:
            pet.refresh_wins()
            self.show()                                     # 先填好再排版面，只要排一次
        self.bind("<Map>", lambda _e: self._look())
        self.bind("<Destroy>", lambda e: self._stop() if e.widget is self else None)

    def _line_up(self, room: int) -> None:
        """小螢幕一排放不下六顆按鈕：分成兩排，不要切掉最後一顆。"""
        gap = self._fonts.px(6)
        many = len(self._buttons)
        if sum(button.winfo_reqwidth() + gap for button in self._buttons) > room:
            many = (many + 1) // 2
        if many != self._in_a_row:
            self._in_a_row = many
            for n, button in enumerate(self._buttons):
                button.grid(row=n // many, column=n % many, sticky="ew", padx=(0, gap), pady=(gap if n >= many else 0, 0))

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
                               **{k: v for k, v in self._pet.outfit_cache(p).items() if k in catalog.SLOT_NAMES or k == "mark"}), n % 2 == 1)
                 for n, p in enumerate(state.pets)]
        have, total = model.dex_progress(state)
        goal = next_goal(state, self._pet._now())
        at = self._pet._now()
        guest = guests.visiting(state, at.date())
        light, clock = furniture.light_at(at.hour), (at.hour, at.minute // 5 * 5)
        seen = (light, clock, now, goal, looks, self._chosen, pet.name, pet.bond, have, total, repr(state.nest), (album.hanging(state) or {}).get("key"), guest)
        if seen == self._seen:
            return
        self._seen = seen
        from PIL import ImageTk
        picture, self._spans = nest.picture(state.nest, looks, self._k, self._chosen, light, clock, album.nest_frame(state, self._k, light),
                                           guests.look(guest) if guest else None, seasons.scene(at.date()))
        self._photo = ImageTk.PhotoImage(picture, master=self)
        self._scene.configure(image=self._photo)
        self._name.configure(text=pet.name)
        self._kind.configure(text=now.kind)
        self._hearts.configure(text=talk.hearts(pet.bond))
        self._mood.configure(text=now.mood)
        self._goal.configure(text=now.goal)
        self._next.configure(text=goal)
        self._dex.configure(text=f"圖鑑 {have}/{total}")
        self._feed.state(["!disabled" if now.can_feed else "disabled"])
        width, tall = self._fonts.px(220), self._fonts.px(8)
        self._bar.delete("all")
        theme.rounded(self._bar, 0, 0, width, tall, tall / 2, theme.SELECTED)
        if now.done:
            theme.rounded(self._bar, 0, 0, max(tall, width * now.done / now.need), tall, tall / 2, "#C98468")
