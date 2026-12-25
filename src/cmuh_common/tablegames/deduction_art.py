"""推理晚宴的像素小圖：六位客人、六樣餐具、九個房間（使用者 2026-12-25：更細緻、更有質感）。"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..desk_pet.furniture import Pen
from ..game_art import _cached

_WHITE, _SILVER, _DARK, _WOOD = "#FBF7EE", "#C9D3DB", "#2E2A33", "#9A6440"


def _face(p: Pen, skin: str = "#FBD9B5", top: int = 4) -> None:
    """小蟎的臉：每位客人共用，帽子和頭髮各畫各的。"""
    p.oval(1, top, 11, 11, skin)
    p.dots("#2B1D17", (4, 8), (8, 8))
    p.dots("#F2A48C", (3, 9), (9, 9))
    p.dots("#B5524A", (6, 9))


def _chef(p: Pen) -> None:
    _face(p)
    p.oval(2, 0, 6, 4, _WHITE)
    p.oval(6, 0, 10, 4, _WHITE)
    p.box(3, 3, 9, 5, _WHITE)
    p.box(3, 5, 9, 5, "#DAD3C4")


def _gardener(p: Pen) -> None:
    _face(p, "#F3C79C")
    p.oval(3, 0, 9, 5, "#ECC873")
    p.box(0, 5, 12, 5, "#DDB458")
    p.box(3, 4, 9, 4, "#5E9B63")


def _butler(p: Pen) -> None:
    p.oval(1, 2, 11, 8, "#A9A7AD")
    _face(p, top=5)
    p.dots("#E3C063", (7, 7), (9, 7), (9, 9), (7, 9))
    p.box(4, 11, 8, 11, _DARK)
    p.dots("#D8453A", (6, 11))


def _pianist(p: Pen) -> None:
    p.oval(4, 0, 8, 3, "#6B4A8C")
    p.oval(0, 2, 12, 11, "#6B4A8C")
    _face(p, top=5)
    p.dots("#F6D67A", (1, 10), (11, 10))


def _writer(p: Pen) -> None:
    _face(p, "#F6CDA6")
    p.oval(1, 1, 12, 5, "#8C3F35")
    p.dots("#8C3F35", (6, 0))
    p.dots(_DARK, (3, 7), (5, 7), (7, 7), (9, 7), (6, 8), (3, 8), (9, 8))


def _captain(p: Pen) -> None:
    _face(p, "#EDBE95")
    p.oval(2, 9, 10, 12, _WHITE)
    p.dots("#B5524A", (6, 9))
    p.oval(1, 0, 11, 5, _WHITE)
    p.box(2, 4, 10, 5, "#2F4F7F")
    p.dots("#F6D67A", (6, 2), (6, 3))


def _spoon(p: Pen) -> None:
    p.oval(3, 0, 8, 6, _SILVER)
    p.dots(_WHITE, (5, 2), (4, 3))
    p.box(5, 6, 6, 12, "#AEBAC4")


def _fork(p: Pen) -> None:
    for x in (3, 5, 7):
        p.box(x, 0, x, 4, _SILVER)
    p.box(3, 4, 7, 6, _SILVER)
    p.box(5, 6, 5, 12, "#AEBAC4")


def _chopsticks(p: Pen) -> None:
    for x in (3, 7):
        p.box(x, 0, x + 1, 12, "#B5524A")
        p.box(x, 9, x + 1, 12, "#E7C38C")
        p.box(x, 2, x + 1, 2, "#F6D67A")


def _straw(p: Pen) -> None:
    for y in range(2, 13):
        p.box(4, y, 5, y, "#D9635A" if y // 2 % 2 else _WHITE)
    for x in range(5, 10):
        p.box(x, 1, x, 2, _WHITE if x % 3 else "#D9635A")


def _plate(p: Pen) -> None:
    p.oval(0, 1, 12, 12, _WHITE)
    p.oval(3, 4, 9, 9, "#D8E3EA")
    p.dots("#E48AA5", (6, 2), (2, 6), (10, 6), (6, 11))


def _mitt(p: Pen) -> None:
    p.oval(2, 0, 8, 8, "#D8675C")
    p.box(2, 4, 8, 9, "#D8675C")
    p.oval(7, 4, 11, 8, "#D8675C")
    p.box(2, 10, 8, 12, _WHITE)
    p.dots("#F6D67A", (4, 3), (6, 5), (4, 7))


def _hall(p: Pen) -> None:
    p.oval(1, 0, 11, 8, _WOOD)
    p.box(1, 4, 11, 12, _WOOD)
    p.box(6, 1, 6, 12, "#5F3B26")
    p.box(3, 4, 4, 10, "#B47B52")
    p.box(8, 4, 9, 10, "#B47B52")
    p.dots("#F6D67A", (5, 7), (7, 7))


def _kitchen(p: Pen) -> None:
    p.box(1, 5, 11, 11, "#6FA4C9")
    p.box(0, 6, 12, 7, "#4F7FA3")
    p.box(2, 3, 10, 4, "#8FBEDD")
    p.dots(_DARK, (6, 2))
    p.dots(_WHITE, (3, 9), (3, 10))


def _study(p: Pen) -> None:
    for x, top, colour in ((1, 1, "#B5524A"), (4, 3, "#5E9B63"), (7, 0, "#4F7FA3")):
        p.box(x, top, x + 2, 11, colour)
        p.box(x, top + 2, x + 2, top + 2, "#F6D67A")
    p.box(0, 12, 12, 12, _WOOD)


def _garden(p: Pen) -> None:
    p.box(6, 6, 6, 12, "#5E9B63")
    p.dots("#5E9B63", (5, 10), (4, 9), (7, 11), (8, 10))
    for x, y in ((4, 0), (1, 3), (7, 3), (4, 5)):
        p.oval(x, y, x + 4, y + 3, "#E98BA6")
    p.oval(5, 3, 7, 5, "#F6D67A")


def _greenhouse(p: Pen) -> None:
    p.shape("#BFE3EA", (6, 0), (12, 5), (0, 5))
    p.box(0, 5, 12, 12, "#BFE3EA")
    p.box(6, 1, 6, 12, "#7FA8B0")
    p.box(0, 5, 12, 5, "#7FA8B0")
    p.oval(1, 8, 5, 12, "#5E9B63")
    p.oval(7, 7, 11, 12, "#7DB97F")
    p.dots("#E98BA6", (3, 9), (9, 9))


def _music(p: Pen) -> None:
    p.box(0, 1, 12, 6, _DARK)
    p.box(0, 7, 12, 9, _WHITE)
    for x in (2, 4, 8, 10):
        p.box(x, 7, x, 8, _DARK)
    p.box(1, 10, 2, 12, _DARK)
    p.box(10, 10, 11, 12, _DARK)
    p.dots("#F6D67A", (5, 3), (6, 3), (7, 3))


def _dining(p: Pen) -> None:
    p.oval(1, 3, 11, 13, _SILVER)
    p.box(0, 10, 12, 13, "#FFFFFF")
    p.box(0, 11, 12, 11, "#AEBAC4")
    p.dots("#F6D67A", (6, 2))
    p.dots(_WHITE, (4, 5), (3, 6), (3, 7))


def _attic(p: Pen) -> None:
    p.shape("#B5524A", (6, 0), (12, 7), (0, 7))
    p.box(2, 7, 10, 12, "#F0DDB8")
    p.oval(4, 7, 8, 11, "#7FB2CF")
    p.box(6, 7, 6, 11, _WHITE)
    p.box(4, 9, 8, 9, _WHITE)


def _cellar(p: Pen) -> None:
    p.oval(1, 0, 11, 12, _WOOD)
    p.box(2, 3, 10, 3, "#6D7780")
    p.box(2, 9, 10, 9, "#6D7780")
    p.box(4, 1, 4, 11, "#B47B52")
    p.oval(5, 5, 7, 7, _DARK)


DRAW: dict[str, Callable[[Pen], None]] = {
    "主廚阿德": _chef, "園丁小林": _gardener, "管家老周": _butler, "鋼琴老師": _pianist, "推理小說家": _writer, "退休船長": _captain,
    "湯匙": _spoon, "叉子": _fork, "筷子": _chopsticks, "吸管": _straw, "紙盤": _plate, "隔熱手套": _mitt,
    "大廳": _hall, "廚房": _kitchen, "書房": _study, "花園": _garden, "溫室": _greenhouse, "琴房": _music, "餐廳": _dining, "閣樓": _attic, "地窖": _cellar,
}
CELLS = 16                                          # 每張小圖都是 16 格見方


def icon(card: str, size: int, faded: bool = False) -> Any:
    """`size` 點見方的小圖；`faded` 是已經排除的，變淡。"""
    def make() -> Any:
        from PIL import Image
        pen = Pen()
        DRAW[card](pen)
        art = pen.outlined()
        art = art.crop(art.getbbox())
        whole = Image.new("RGBA", (CELLS, CELLS))
        whole.alpha_composite(art, ((CELLS - art.width) // 2, (CELLS - art.height + 1) // 2))
        if faded:
            whole.putalpha(whole.getchannel("A").point([alpha * 2 // 5 for alpha in range(256)]))
        step = max(1, round(size / CELLS))
        return whole.resize((CELLS * step, CELLS * step), Image.Resampling.NEAREST).resize((size, size), Image.Resampling.LANCZOS)
    return _cached("dinner", make, card, size, faded)
