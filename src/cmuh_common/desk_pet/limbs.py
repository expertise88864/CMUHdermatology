"""耳朵和尾巴怎麼動：把 `traits` 的圖歪一點、垂一點，不另外畫一套（使用者 2026-12-28）。

`Look.tail`：0 平常；1、2 往身體那邊擺；3 垂著。沒有自己尾巴的品種，動的是身體最後面那一小截。
`Look.ears`：0 豎著；1 一隻耳朵抖一下；2 往後貼；3 垂下來。
新的品種在 `traits.HEAD` 加了耳朵，要會動就在 `EARS` 登記；沒登記的不動，不會畫壞。純函式。
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .sprites import _Grid

REST, IN, FAR, LOW = 0, 1, 2, 3
UP, TWITCH, BACK, DROOP = 0, 1, 2, 3
_DROP = {TWITCH: (1, 0), BACK: (1, 1), DROOP: (2, 2)}      # 左、右耳各往下幾格
#: 品種 → 耳朵佔左右各幾欄（0 是一半）；中間的角不跟著動
EARS = {"night": 0, "tiger": 0, "bunny": 0, "cow": 3, "squirrel": 0, "snail": 0, "butterfly": 0}
#: 又短又圓的耳朵只往下會整個沉進頭裡，像突然沒有耳朵：改成往旁邊倒，一樣看得到
ROUND = {"tiger", "squirrel"}


def ears(rows: Sequence[str], variety: str, how: int) -> tuple[str, ...]:
    """頭上的圖，耳朵往下降幾格；底下那一列之外的被頭蓋住，剪掉。"""
    if not how or variety not in EARS:
        return tuple(rows)
    wide = max(len(r) for r in rows)
    side = EARS[variety] or wide // 2
    left, right = (min(d, 1) for d in _DROP[how]) if EARS[variety] else _DROP[how]      # 長在旁邊的耳朵，只往下一格
    room = 1 if variety in ROUND else 0                      # 兩邊各多留一欄（貼上時對齊中間，不會偏）
    out = [["."] * (wide + 2 * room) for _ in rows]
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            drop = left if x < side else right if x >= wide - side else 0
            lean = 0 if not room or not drop else -1 if x < side else 1
            if c != "." and y + drop < len(rows):
                out[y + drop][x + room + lean] = c
    return tuple("".join(r) for r in out)


def tail(rows: Sequence[str], how: int) -> tuple[str, ...]:
    """豎著的尾巴：越上面擺得越多；垂下來就矮一截。`rows` 最後一列接在身體上。"""
    if not rows or not how:
        return tuple(rows)
    if how == LOW:
        keep = [r for n, r in enumerate(rows) if n < 2 or n >= len(rows) // 2]
        return tuple(keep)
    top = len(rows) - 1
    lean = [round((how * 1.5) * ((top - y) / top) ** 1.5) for y in range(len(rows))]
    wide = max(len(r) for r in rows) + max(lean)
    return tuple(("." * lean[y] + row).ljust(wide, ".")[:wide] for y, row in enumerate(rows))


def wag(g: _Grid, how: int, reach: int = 6) -> None:
    """沒有自己尾巴的：身體最後面那幾欄抬高（1、2）或放低（3），越尖動越多。畫輪廓以前叫。"""
    if not how:
        return
    first = next((x for x in range(g.w) if any(g.part[y * g.w + x] == 2 for y in range(g.h))), None)
    if first is None:
        return
    for n in range(reach):
        x = first + n
        up = -1 if how == LOW else round(how * 1.5 * (1 - n / reach))
        if how == LOW and n >= reach // 2 or not up:
            continue
        column = [(g.get(x, y), g.pt(x, y)) for y in range(g.h)]
        if any(part not in (0, 2) for _c, part in column):   # 碰到腳或頭就不動
            break
        for y in range(g.h):
            c, part = column[y + up] if 0 <= y + up < g.h else (None, 0)
            g.a[y * g.w + x], g.part[y * g.w + x] = c, part
