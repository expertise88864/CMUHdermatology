"""小蟎的細表情：眨眼的中間格、半睡半醒、好奇、得意、嘟嘴、感動、嚼東西（使用者 2026-12-28）。

開心、睡著、難過、驚訝那幾種在 `sprites` 和 `poses` 原本的地方；這裡是後來加的，平常站著和其他姿勢共用。
眼睛是 2×3 格（小時候 2×2），`x`、`y` 是左上角。純函式。
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .sprites import _Grid

BLINK, HALF, LID, CURIOUS, PROUD, SULKY, MOVED, CHEW = "blink", "half", "lid", "curious", "proud", "sulky", "moved", "chew"
ALL = frozenset({BLINK, HALF, LID, CURIOUS, PROUD, SULKY, MOVED, CHEW})
GAZING = frozenset({"normal", "wow", HALF, LID, CURIOUS, SULKY, MOVED, CHEW})      # 眼珠會跟著看的表情

SHUT = frozenset({"happy", "sleep", "yawn", BLINK, PROUD})                       # 眼睛是一條線的


def eye(g: _Grid, mood: str, x: int, y: int, h: int, right: bool) -> bool:
    """一隻眼睛。不是這裡的表情就回 False，由原來的地方畫。"""
    if mood not in ALL:
        return False
    if mood == BLINK:
        g.set(x, y + h - 1, "e")
        g.set(x + 1, y + h - 1, "e")
    elif mood in (LID, HALF):                                 # 眼皮蓋到一半
        for dx in (0, 1):
            g.set(x + dx, y, "s")
            for j in range(1, h):
                g.set(x + dx, y + j, "e")
        if h > 2:
            g.set(x + 1, y + 2, "w")
    elif mood == PROUD:                                     # 閉著眼睛、挑著眉毛，嘴角很滿意
        for dx in (0, 1):
            g.set(x + dx, y + 1, "e")
            g.set(x + dx, y - 1, "o")
    elif mood == SULKY:                                     # 眉頭往中間壓，眼睛瞇小一點
        for n in range(3) if h > 2 else ():
            g.set(x + (n - 1 if not right else 2 - n), y - 1 + (n > 1), "o")
        for j in range(1, h):
            g.set(x, y + j, "e")
            g.set(x + 1, y + j, "e")
        g.set(x + (1 if right else 0), y + 1, "w")
    else:
        tall = h + (mood != CHEW)
        top = y - (mood != CHEW)
        for j in range(tall):
            g.set(x, top + j, "e")
            g.set(x + 1, top + j, "e")
        g.set(x, top, "w")
        if mood == MOVED:                                   # 眼眶裡一點水光
            g.set(x + 1, top + tall - 2, "w")
            g.set(x, top + tall - 1, "Z")
            g.set(x + 1, top + tall - 1, "Z")
        elif mood == CURIOUS and h > 2:
            g.set(x, top + 1, "w")
            g.set(x + 1, top + 3, "w")
        elif h > 2:
            g.set(x + 1, y + 2, "w")
    return True


def mouth(g: _Grid, mood: str, x: int, y: int) -> bool:
    """嘴巴；`x`、`x + 1` 是中間兩格。眨眼時嘴巴不變，所以 `BLINK`、`HALF` 不在這裡。"""
    if mood == LID:
        dots = ((0, 0, "m"), (1, 0, "m"))
    elif mood == CURIOUS:
        dots = ((0, 0, "m"), (1, 0, "m"), (0, 1, "m"), (1, 1, "m"))
    elif mood == PROUD:
        dots = ((-1, 0, "m"), (0, 1, "m"), (1, 1, "m"), (2, 0, "m"))
    elif mood == SULKY:
        dots = ((0, 1, "m"), (1, 1, "m"), (-3, 0, "p"), (-3, 1, "p"), (-2, 1, "p"), (4, 0, "p"), (4, 1, "p"), (3, 1, "p"))
    elif mood == MOVED:
        dots = ((-1, 1, "m"), (0, 0, "m"), (1, 1, "m"), (2, 0, "m"))
    elif mood == CHEW:                                      # 閉著嘴嚼，腮幫子鼓一邊
        dots = ((0, 0, "m"), (2, 0, "p"), (3, 0, "p"), (2, 1, "p"), (3, 1, "p"))
    else:
        return False
    for dx, dy, c in dots:
        g.set(x + dx, y + dy, c)
    return True
