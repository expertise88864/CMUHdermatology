"""衣櫃與圖鑑左邊的大展示台，和「還沒拿到」的東西怎麼畫（使用者 2026-12-25）。

還沒拿到的品種畫成牠的蛋（花色淡淡的），服裝只有那一件有顏色、身體是淺灰，看得出自己在收集什麼。
"""
from __future__ import annotations

import tkinter as tk
from dataclasses import replace
from functools import lru_cache
from typing import Any

from . import catalog, furniture, nest, sprites

WIDE, TALL = 48, 42                              # 展示台幾格寬、高
_LEFT, _TOP = 60, 24                             # 從房間的哪裡切下來（中間，避開兩邊的毛）
FEET = nest.FEET - _TOP
_BODY, _EDGE = (229, 225, 219), (190, 184, 176)  # 灰影子的身體和輪廓
_PAPER = (255, 255, 255)
_BEAT_MS = 420
_BLINK = 9                                       # 每幾拍眨一次眼


def _faded(image: Any, keep: float) -> Any:
    from PIL import Image
    out = Image.blend(Image.new("RGB", image.size, _PAPER), image.convert("RGB"), keep).convert("RGBA")
    out.putalpha(image.getchannel("A"))
    return out


def shade(image: Any) -> Any:
    """一般的灰影子。"""
    from PIL import Image
    out = Image.new("RGBA", image.size, (*_BODY, 255))
    out.putalpha(image.getchannel("A"))
    return out


@lru_cache(maxsize=128)
def egg(variety: str) -> Any:
    """還沒收集到的品種：牠的蛋，花色淡淡的。"""
    return _faded(nest.cells(sprites.Look(0, variety, "sleep")), .55)


@lru_cache(maxsize=128)
def only(look: sprites.Look, *slots: str) -> Any:
    """只有 `slots` 那幾件有顏色，小蟎自己是淺灰的影子。"""
    from PIL import Image
    worn, bare = sprites.render(look), sprites.render(replace(look, **dict.fromkeys(slots, "")))
    image = Image.new("RGBA", (worn.w, worn.h))
    cells = []
    for y in range(worn.h):
        for x in range(worn.w):
            here = worn.at(x, y)
            if here is None:
                cells.append((0, 0, 0, 0))
            elif here != bare.at(x, y):
                cells.append(tuple(round(c * .72 + 255 * .28) for c in bytes.fromhex(here[1:])) + (255,))
            else:
                rim = any(worn.at(x + dx, y + dy) is None if 0 <= x + dx < worn.w and 0 <= y + dy < worn.h else True for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                cells.append((*(_EDGE if rim else _BODY), 255))
    image.putdata(cells)
    return image.crop(image.getbbox() or (0, 0, 1, 1))


@lru_cache(maxsize=16)
def floor(wall: str) -> Any:
    """空的展示台。"""
    return furniture.lit_room(wall, furniture.DAY).crop((_LEFT, _TOP, _LEFT + WIDE, _TOP + TALL)).convert("RGBA")


def scene(wall: str, subject: Any, lift: int = 0) -> Any:
    """`subject` 站在小窩的地板上；`lift` 是跳起來幾格。"""
    if subject.size == (WIDE, TALL):                 # 相簿裡的照片：已經是一整張
        return subject
    image = floor(wall).copy()
    body = furniture.grounded(subject)
    image.paste(body, ((WIDE - body.width) // 2, FEET - body.height - lift), body)
    return image


class Showcase(tk.Label):
    """大展示台。`show` 給小蟎的樣子就會眨眼，給圖就靜靜擺著；視窗關掉或看不到時不動。"""

    def __init__(self, parent: tk.Misc, k: int, wall: str) -> None:
        super().__init__(parent, bd=0, width=WIDE * k, height=TALL * k, image=tk.PhotoImage(master=parent))
        self._k, self._wall = k, wall
        self._subject: Any = None
        self._beat, self._hop = 0, 0
        self._photos: dict[Any, Any] = {}
        self._timer = self.after(_BEAT_MS, self._tick)
        self.bind("<Destroy>", lambda _e: self.after_cancel(self._timer))

    def show(self, subject: Any, *, hop: bool = False) -> None:
        if subject is self._subject or isinstance(subject, sprites.Look) and subject == self._subject:
            return
        self._subject, self._hop, self._beat = subject, int(hop), 0
        self._photos.clear()
        self._draw()

    def _draw(self) -> None:
        from PIL import Image, ImageTk
        subject = self._subject
        if subject is None:
            return
        if isinstance(subject, sprites.Look):
            if self._beat % _BLINK == _BLINK - 1 and subject.stage:
                subject = replace(subject, mood="sleep")
            key: Any = (subject, self._hop)
        else:
            key = (id(subject), self._hop)
        if key not in self._photos:
            image = scene(self._wall, nest.cells(subject) if isinstance(subject, sprites.Look) else subject, self._hop)
            self._photos[key] = ImageTk.PhotoImage(image.resize((WIDE * self._k, TALL * self._k), Image.Resampling.NEAREST), master=self)
        self.configure(image=self._photos[key])

    def _tick(self) -> None:
        self._timer = self.after(_BEAT_MS, self._tick)
        if self.winfo_viewable() and (self._hop or isinstance(self._subject, sprites.Look)):
            self._beat, was, self._hop = self._beat + 1, self._hop, 0
            if was or self._beat % _BLINK in (0, _BLINK - 1):
                self._draw()


def owners(state: Any, kind: str, key: Any) -> str:
    """圖鑑的一格和家裡的誰有關：哪幾隻是這個品種、誰穿著這一件。"""
    everyone = [*state.pets, *state.family]
    if kind == "varieties":
        names = [p.name for p in everyone if p.stage == catalog.ADULT and p.variety == key]
        return f"家裡的{'、'.join(names)}就是。" if names else ""
    if kind == "stages":
        names = [p.name for p in everyone if str(p.stage) == key]
        return f"{'、'.join(names)}現在是這個階段。" if names else ""
    names = [p.name for p in everyone if key in p.outfit.values()]
    return f"{'、'.join(names)}正穿著。" if names else ""
