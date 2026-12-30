"""牠的小檔案：長什麼樣子、哪一天孵的，還有你慢慢發現的小秘密（使用者 2026-12-30）。"""
from __future__ import annotations

from datetime import date
from tkinter import ttk
from typing import Any

from .. import ui_theme as theme
from . import birthmarks, catalog, friends, kin, nature, quirks, showcase, talk, tricks


def _date(value: str) -> str:
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return ""
    return f"{day.year}/{day.month}/{day.day}"


def rows(pet: Any, today: date, state: Any = None) -> list[tuple[str, str, bool]]:
    """（哪一項，內容，知道了沒有）。"""
    out = []
    if born := _date(pet.hatched_on):
        out.append(("孵出來", f"{born}，今天第 {(today - date.fromisoformat(pet.hatched_on)).days + 1} 天", True))
    if pet.stage:
        out.append(("長相", birthmarks.words(pet.mark, pet.variety), True))
    if pet.stage and state is not None:
        like = kin.looks_like(state, pet)
        out.append(("家人", kin.story(state, pet) + (f"。{like}" if like else ""), True))
    out.append(("性格", f"{nature.BY_ID[pet.nature].name}，最喜歡{nature.BY_ID[pet.nature].likes_text}", True))
    if pet.stage:
        can = [tricks.TRICKS[t] for t in tricks.known(pet)]
        out.append(("會的招式", "、".join(can) if can else "還沒有。按右鍵「陪牠玩」教牠一招", bool(can)))
    if pet.stage and state is not None:
        near = [f"{other.name}（{friends.title(state, pet, other)}，{friends.times(row)} 次）" for other, row in friends.pals(state, pet)[:3]]
        out.append(("朋友", "、".join(near) if near else "還沒有。把牠放在另一隻旁邊，牠們會自己找事做", bool(near)))
    for kind in quirks.KINDS:
        day = pet.found.get(kind.id, "")
        out.append((kind.name, f"{quirks.text(pet, kind.id)}（{_date(day)} 發現）" if day else f"還不知道。{kind.hint}", bool(day)))
    return out


class ProfileWindow:
    def __init__(self, ctl: Any, pet_id: int) -> None:
        from .rooms import _label, _look, _window
        self.ctl, state = ctl, ctl.state
        self.pet = next((p for p in (*state.pets, *state.family) if p.id == pet_id), state.pets[0])
        pet = self.pet
        self.win, self.fonts, body = _window(ctl, f"{pet.name}的小檔案", 880, 560)
        fonts = self.fonts
        body.columnconfigure(1, weight=1)
        side = ttk.Frame(body)
        side.grid(row=0, column=0, sticky="n", padx=(0, fonts.px(28)))
        self.stage = showcase.Showcase(side, fonts.px(5.4), state.nest["wall"])
        self.stage.pack()
        self.stage.show(_look(ctl, pet, "normal"))                 # 眼睛張開，看得到顏色
        kind = catalog.VARIETY_BY_ID[pet.variety].name if pet.stage == catalog.ADULT else catalog.STAGES[pet.stage].name
        _label(side, fonts, 19, bold=True, text=pet.name).pack(anchor="w", pady=(fonts.px(12), 0))
        _label(side, fonts, 14, quiet=True, text=kind).pack(anchor="w", pady=(fonts.px(2), 0))
        ttk.Label(side, text=talk.hearts(pet.bond), font=fonts.get(14), foreground="#B5525F", padding=0).pack(anchor="w", pady=(fonts.px(4), 0))
        ttk.Button(side, text="家族樹", command=lambda: ctl.open_tree(pet.id)).pack(anchor="w", pady=(fonts.px(14), 0))
        table = ttk.Frame(body)
        table.grid(row=0, column=1, sticky="new")
        table.columnconfigure(1, weight=1)
        for n, (name, words, known) in enumerate(rows(pet, ctl.today(), state)):
            _label(table, fonts, 14, quiet=True, text=name).grid(row=n, column=0, sticky="nw", padx=(0, fonts.px(18)), pady=fonts.px(6))
            line = ttk.Label(table, text=words, font=fonts.get(14), padding=0, foreground=theme.INK if known else theme.MUTED, wraplength=fonts.px(400), justify="left")
            line.grid(row=n, column=1, sticky="w", pady=fonts.px(6))
