"""家族樹和「誰來顧這顆蛋」兩個視窗（使用者 2026-12-30）。"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Sequence
from tkinter import ttk
from typing import Any

from .. import ui_layout
from .. import ui_theme as theme
from . import birthmarks, catalog, friends, kin, nature, nest

_WIDE, _HIGH = 160, 132                                     # 樹上一格
_UP = 74                                                    # 兩排中間留給線的高度
_ACROSS = 5                                                 # 一排最多幾隻
_LINE, _MINE = "#B9C2BD", "#5E8C78"
_KEEPER, _CHOSEN = "#FFFFFF", "#E4EFE9"


def _kind(pet: Any) -> str:
    return catalog.VARIETY_BY_ID[pet.variety].name if pet.stage == catalog.ADULT else catalog.STAGES[pet.stage].name


def _photo(ctl: Any, pet: Any, size: int, master: Any) -> Any:
    from PIL import Image, ImageTk

    from .rooms import _look
    sprite = nest.cells(_look(ctl, pet, "normal"))
    return ImageTk.PhotoImage(sprite.resize((sprite.width * size, sprite.height * size), Image.Resampling.NEAREST), master=master)


class TreeWindow:
    """中間是現在看的那一隻：上面是顧牠的、再上面是顧牠們的，下面是牠顧大的。點誰就換成看誰。"""

    def __init__(self, ctl: Any, pet_id: int) -> None:
        from .rooms import _label, _window
        self.ctl, self.state = ctl, ctl.state
        self.win, self.fonts, body = _window(ctl, "家族樹", 940, 680)
        fonts = self.fonts
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(body, highlightthickness=0, background=theme.SURFACE)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        foot = ttk.Frame(body)
        foot.grid(row=1, column=0, sticky="ew", pady=(fonts.px(10), 0))
        self.name = _label(foot, fonts, 17, bold=True)
        self.name.pack(anchor="w")
        self.story = ttk.Label(foot, font=fonts.get(14), padding=0, foreground=theme.INK, justify="left")
        self.story.pack(anchor="w", pady=(fonts.px(4), 0))
        self.pals = ttk.Label(foot, font=fonts.get(14), padding=0, foreground=theme.INK, justify="left")
        self.pals.pack(anchor="w", pady=(fonts.px(4), 0))
        self.photos: list[Any] = []
        self.shown = 0
        self.look(pet_id)
        self.canvas.bind("<Configure>", lambda _e: self.look(self.shown))

    def look(self, pet_id: int) -> None:
        everyone = kin.everyone(self.state)
        pet = everyone.get(pet_id) or self.state.pets[0]
        self.shown = pet.id
        px, canvas = self.fonts.px, self.canvas
        canvas.delete("all")
        self.photos.clear()
        rows = [kin.elders(self.state, pet), kin.keepers(self.state, pet), [pet], kin.children(self.state, pet)]
        most = max(2, min(_ACROSS, max(canvas.winfo_width(), px(600)) // px(_WIDE + 16)))
        hidden = max(0, len(rows[3]) - most)
        rows[3] = rows[3][-most:]                           # 最近的幾隻
        used = [row for row in rows if row]
        room = max(canvas.winfo_height(), px(400))
        step = min(px(_HIGH + _UP), max(px(_HIGH + 18), (room - px(_HIGH)) // max(1, len(used) - 1)))
        top = max(0, (room - step * (len(used) - 1) - px(_HIGH)) // 2)
        middle, spots = max(canvas.winfo_width(), px(600)) // 2, {}
        for n, row in enumerate(used):
            for k, p in enumerate(row):
                spots[p.id] = middle + round((k - (len(row) - 1) / 2) * px(_WIDE + 16)), top + n * step
        for a, b in kin.lines_up(self.state):               # 線先畫，壓在格子下面
            if a in spots and b in spots and spots[a][1] < spots[b][1]:
                self._line(spots[a], spots[b], pet.id in (a, b))
        for row in used:
            for p in row:
                self._cell(p, spots[p.id], p is pet)
        if hidden:
            canvas.create_text(middle, top + (len(used) - 1) * step + px(_HIGH + 12), text=f"更早還有 {hidden} 隻", font=self.fonts.get(13), fill=theme.MUTED)
        kids = len(rows[3]) + hidden
        self.name.configure(text=f"{pet.name}　{_kind(pet)}・{nature.BY_ID[pet.nature].name}")
        like, near = kin.looks_like(self.state, pet), friends.pals(self.state, pet)[:4]
        self.story.configure(text="。".join(t for t in (kin.story(self.state, pet), like, f"顧大了 {kids} 隻" if kids else "") if t), wraplength=px(880))
        self.pals.configure(text="　".join(f"{friends.title(self.state, pet, o)}：{o.name}（{friends.times(row)} 次）" for o, row in near) or "還沒有和誰一起做過什麼", wraplength=px(880))

    def _line(self, a: tuple[int, int], b: tuple[int, int], mine: bool) -> None:
        px = self.fonts.px
        x1, y1, x2, y2 = a[0], a[1] + px(_HIGH), b[0], b[1]
        half = (y1 + y2) // 2
        self.canvas.create_line([x1, y1, x1, half, x2, half, x2, y2], fill=_MINE if mine else _LINE, width=px(2))

    def _cell(self, pet: Any, spot: tuple[int, int], chosen: bool) -> None:
        x, y = spot
        px, canvas, tag = self.fonts.px, self.canvas, f"pet{pet.id}"
        canvas.create_rectangle(x - px(_WIDE) // 2, y, x + px(_WIDE) // 2, y + px(_HIGH), fill=_CHOSEN if chosen else _KEEPER, outline=_MINE if chosen else _LINE, width=px(2 if chosen else 1), tags=tag)
        self.photos.append(_photo(self.ctl, pet, max(1, px(2.5)), self.win))
        canvas.create_image(x, y + px(88), image=self.photos[-1], anchor="s", tags=tag)
        canvas.create_text(x, y + px(101), text=pet.name, font=self.fonts.get(14, bold=True), fill=theme.INK, tags=tag)
        note = kin.ordinal(kin.generation(self.state, pet)) if pet.stage else "還是蛋"
        canvas.create_text(x, y + px(118), text=note, font=self.fonts.get(12), fill=theme.MUTED, tags=tag)
        if not chosen:
            canvas.tag_bind(tag, "<Button-1>", lambda _e, n=pet.id: self.look(n))
            canvas.tag_bind(tag, "<Enter>", lambda _e: canvas.configure(cursor="hand2"))
            canvas.tag_bind(tag, "<Leave>", lambda _e: canvas.configure(cursor=""))


class KeeperWindow:
    """選一隻或兩隻顧這顆蛋；上面寫孵出來可能會像什麼。"""

    def __init__(self, ctl: Any, egg_id: int) -> None:
        from .rooms import _label, _window
        self.ctl, self.state = ctl, ctl.state
        self.egg = kin.everyone(self.state)[egg_id]
        self.win, self.fonts, body = _window(ctl, f"誰來顧{self.egg.name}", 720, 600)
        fonts = self.fonts
        top = ttk.Frame(body)
        top.pack(fill="x")
        self.photos = [_photo(ctl, self.egg, max(1, fonts.px(3)), self.win)]
        tk.Label(top, image=self.photos[0], bd=0, background=theme.SURFACE).pack(side="left", padx=(0, fonts.px(16)))
        words = ttk.Frame(top)
        words.pack(side="left", fill="x", expand=True)
        _label(words, fonts, 17, bold=True, text="選一隻或兩隻").pack(anchor="w")
        self.maybe = ttk.Label(words, font=fonts.get(14), padding=0, foreground=theme.INK, wraplength=fonts.px(520), justify="left")
        self.maybe.pack(anchor="w", pady=(fonts.px(4), 0))
        foot = ttk.Frame(body)
        foot.pack(side="bottom", fill="x", pady=(fonts.px(12), 0))
        self.ok = ttk.Button(foot, text="就這樣", style="Primary.TButton", command=self._done)
        self.ok.pack(side="left")
        ttk.Button(foot, text="取消", command=self.win.destroy).pack(side="right")
        self.list = ui_layout.ScrollArea(body, widest=2000)
        self.list.pack(fill="both", expand=True, pady=(fonts.px(12), 0))
        self.picked = [n for n in self.egg.kin if n in {p.id for p in kin.able(self.state)}]
        self.marks: dict[int, tk.BooleanVar] = {}
        for pet in kin.able(self.state):
            self._row(pet)
        self.list.follow_wheel()
        self._tell()

    def _row(self, pet: Any) -> None:
        from .rooms import _label
        fonts = self.fonts
        row = ttk.Frame(self.list.body)
        row.pack(fill="x", pady=fonts.px(2))
        self.marks[pet.id] = tk.BooleanVar(self.win, pet.id in self.picked)
        ttk.Checkbutton(row, variable=self.marks[pet.id], command=lambda: self._pick(pet.id)).pack(side="left")
        self.photos.append(_photo(self.ctl, pet, max(1, fonts.px(2)), self.win))
        face = tk.Label(row, image=self.photos[-1], bd=0, width=fonts.px(76), height=fonts.px(56), background=theme.SURFACE)
        face.pack(side="left")
        name = _label(row, fonts, 15, bold=True, text=pet.name)
        name.pack(side="left", padx=(fonts.px(10), 0))
        about = _label(row, fonts, 13, quiet=True, text=birthmarks.words(pet.mark, pet.variety))
        about.pack(side="left", padx=(fonts.px(10), 0))
        for widget in (row, face, name, about):             # 點整列都可以
            widget.bind("<Button-1>", lambda _e: (self.marks[pet.id].set(not self.marks[pet.id].get()), self._pick(pet.id)))

    def _pick(self, pet_id: int) -> None:
        """選第三隻的時候，最早選的那一隻讓出來。"""
        if self.marks[pet_id].get():
            self.picked = [*(n for n in self.picked if n != pet_id), pet_id][-kin.MOST:]
        else:
            self.picked = [n for n in self.picked if n != pet_id]
        for n, mark in self.marks.items():
            mark.set(n in self.picked)
        self._tell()

    def _tell(self) -> None:
        self.maybe.configure(text=_hopes([p for n in self.picked if (p := kin.everyone(self.state).get(n)) is not None]))
        self.ok.configure(state="normal" if self.picked else "disabled")

    def _done(self) -> None:
        if kin.ask(self.state, self.egg, self.picked):
            self.ctl.mark()
            for pet in (self.ctl.views.get(n) for n in self.picked):
                if pet is not None and not self.ctl.quiet:
                    pet.say("交給我", 1.8)
        self.win.destroy()


def _hopes(who: Sequence[Any]) -> str:
    """孵出來可能會有的記號，一樣的只寫一次。"""
    if not who:
        return "孵出來的樣子會有一點像顧牠的那幾隻。"
    seen = dict.fromkeys(text for p in who for text in birthmarks.features(p.mark, p.variety))
    return f"可能會有：{'、'.join(seen)}。也可能有自己的。"
