"""每一隻天生的記號：臉上一個、身上一個、眼睛的顏色，還有深淺差一點點（使用者 2026-12-30）。

同一種顏色的兩隻也分得出來。記號從孵出來就有，一輩子不變；只是長相，不影響長大、親密度和品種。
代號是四個數字（臉、身上、眼睛、深淺），存在存檔裡：每一排只能往後加，不能改順序。純函式。
"""
from __future__ import annotations

import zlib
from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .sprites import _Grid

FACES = ("雀斑", "一隻黑眼圈", "額頭上一個圓點", "鼻梁一條白線", "白嘴巴", "粗眉毛", "戴著頭套似的頭頂", "後腦勺斜斜一塊")
BODIES = ("尾巴尖", "襪子", "背上一塊", "腰帶", "白肚子", "三個大圓點")
EYES = (("深棕色", "#2b1d17"), ("綠色", "#2f6b3a"), ("藍色", "#2c5aa0"), ("紫色", "#6b3f94"), ("琥珀色", "#a35a12"))
SHADES = ("", "淺一點", "深一點", "暖一點")
_INK, _PALE = "@", "$"                                      # 記號的顏色：和底色對比的、比較淡的
ROWS = (FACES, BODIES, EYES, SHADES)


def pick(pet_id: int, laid_on: str) -> str:
    """同一隻永遠是同一種；以前養的也照這個決定。"""
    n = zlib.crc32(f"mark|{laid_on}|{pet_id}".encode())
    out = ""
    for row in ROWS:
        n, at = divmod(n, len(row))
        out += str(at)
    return out


def valid(mark: object) -> bool:
    return isinstance(mark, str) and len(mark) == len(ROWS) and mark.isascii() and mark.isdigit() and all(int(c) < len(row) for c, row in zip(mark, ROWS, strict=True))


def words(mark: str, variety: str) -> str:
    """寫在牠那一頁的：「額頭上一個圓點、襪子、綠色的眼睛」。"""
    return "、".join(features(mark, variety))


def features(mark: str, variety: str) -> list[str]:
    """看得到的記號，一樣一樣分開。"""
    face, body, eye, _shade = _parts(mark, variety)
    return [FACES[face], *([BODIES[body]] if body >= 0 else []), f"{EYES[eye][0]}的眼睛"]


@lru_cache(maxsize=1024)
def _parts(mark: str, variety: str) -> tuple[int, int, int, int]:
    """花紋本來就很多的品種：身上只留襪子，不和花紋打架。"""
    from . import catalog, traits_art
    face, body, eye, shade = map(int, mark)
    v = catalog.VARIETY_BY_ID.get(variety)
    if v is not None and (v.pattern or variety in traits_art.BODY or variety in ("grape", "cloud")):
        body = 1 if body % 2 else -1
    if v is not None and (v.ghost or variety == "rainbow"):
        shade = 0
    return face, body, eye, shade


# ── 顏色 ──────────────────────────────────────────────────────────────

def _rgb(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def mix(a: str, b: str, k: float) -> str:
    """`a` 往 `b` 靠 `k`。"""
    return "#" + "".join(f"{round(x + (y - x) * k):02x}" for x, y in zip(_rgb(a), _rgb(b), strict=True))


def paint(pal: dict[str, str], mark: str, variety: str, shut: bool = False) -> None:
    """改這一隻的顏色：深淺、眼睛、記號。`shut`：眼睛閉著，那條線照原來的顏色。"""
    _face, body, eye, shade = _parts(mark, variety)
    if shade:
        to, k = (("#ffffff", .22), (pal["s"], .5), ("#ff9a5c", .14))[shade - 1]
        for c in "bsrh":
            pal[c] = mix(pal[c], to, k)
    red, green, blue = _rgb(pal["b"])
    light = red * .3 + green * .59 + blue * .11 > 135
    pal[_INK] = mix(pal["o"], pal["b"], .38) if light else mix(pal["h"], "#ffffff", .35)
    pal[_PALE] = mix(pal["h"], "#ffffff", .6)
    if not shut:
        pal["e"] = EYES[eye][1]
    if body == 1:
        pal["l"] = pal["f"] = pal[_INK]


# ── 畫 ────────────────────────────────────────────────────────────────

def _dot(g: _Grid, x: int, y: int, c: str, part: int) -> None:
    if g.pt(x, y) == part and g.get(x, y) in ("b", "s", "h", "r", _INK):
        g.set(x, y, c)


def face(g: _Grid, mark: str, variety: str, e1: int, e2: int, ey: int, eh: int, my: int) -> None:
    """畫眼睛以前叫：`e1`、`e2` 是兩隻眼睛的左邊，`ey` 是上緣，`my` 是嘴巴。"""
    if not mark:
        return
    kind, middle = _parts(mark, variety)[0], (e1 + e2) // 2 + (e2 - e1 > 3)

    def fill(xs: range, ys: range, c: str = _INK) -> None:
        for y in ys:
            for x in xs:
                _dot(g, x, y, c, 1)

    if kind == 0:
        for x, y in ((e1 - 3, my - 1), (e1 - 1, my - 1), (e1 - 2, my + 1), (e2 + 2, my - 1), (e2 + 3, my + 1)):
            _dot(g, x, y, _INK, 1)
    elif kind == 1:
        fill(range(e1 - 1, e1 + 3), range(ey - 1, ey + eh + 1))
    elif kind == 2:
        for y, xs in ((ey - 5, range(0, 2)), (ey - 4, range(-1, 3)), (ey - 3, range(-1, 3)), (ey - 2, range(0, 2))):
            fill(range(middle + xs.start, middle + xs.stop), range(y, y + 1))
    elif kind == 3:
        fill(range(middle, middle + 1 + (e2 - e1 > 3)), range(0, my), _PALE)
    elif kind == 4:
        fill(range(e1 + 1, e2 + 2), range(my, my + 3), _PALE)
        fill(range(e1, e2 + 3), range(my + 1, my + 2), _PALE)
    elif kind == 5:
        fill(range(e1 - 1, e1 + 2), range(ey - 2, ey - 1))
        fill(range(e2, e2 + 3), range(ey - 2, ey - 1))
    elif kind == 6:
        fill(range(g.w), range(0, ey - 1))
    elif kind == 7:
        for y in range(g.h):
            fill(range(0, e1 + ey - y), range(y, y + 1))


WHOLE, TRUNK, TAIL = "whole", "trunk", "tail"               # 這一塊畫的是整個身體、沒有尾巴的身體，還是只有尾巴


def body(g: _Grid, mark: str, variety: str, where: str = WHOLE) -> None:
    """身體和花紋畫好、穿衣服以前叫。"""
    kind = _parts(mark, variety)[1] if mark else -1
    if kind in (-1, 1) or where == TRUNK and kind == 0 or where == TAIL and kind in (2, 3, 5):       # 襪子只換腳的顏色（`paint`）
        return
    cells = [(n % g.w, n // g.w) for n, part in enumerate(g.part) if part == 2 and g.a[n] is not None]
    if not cells:
        return
    left, right = min(x for x, _ in cells), max(x for x, _ in cells)
    top, low = min(y for _, y in cells), max(y for _, y in cells)
    wide, tall = right - left + 1, low - top + 1
    if kind == 0:
        for x, y in cells:
            if x < left + max(3, round(wide * .24)):
                _dot(g, x, y, _INK, 2)
    elif kind == 2:
        for x, y in cells:
            if left + wide * .3 <= x <= left + wide * .72 and y < top + tall * .5:
                _dot(g, x, y, _INK, 2)
    elif kind == 3:
        for x, y in cells:
            if abs(x - (left + wide * .45)) < 1.6:
                _dot(g, x, y, _INK, 2)
    elif kind == 4:
        for x, y in cells:
            if y > low - max(2, tall * .3):
                _dot(g, x, y, _PALE, 2)
    else:
        for cx, cy in ((.2, .6), (.48, .35), (.72, .65)):
            for x, y in cells:
                if (x - left - wide * cx) ** 2 + (y - top - tall * cy) ** 2 <= 2.3:
                    _dot(g, x, y, _INK, 2)
